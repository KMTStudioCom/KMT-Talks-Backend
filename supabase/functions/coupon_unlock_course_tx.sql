-- 1.1 驗證並計算折後價
create or replace function talks_dev.apply_coupon(
    p_uid           uuid,
    p_coupon_code   text,
    p_original_price bigint,
    p_course_id     int default null
) returns bigint language plpgsql as $$
declare
    v_coupon   talks_dev.coupon%rowtype;
    v_now      timestamptz := now();
    v_used_cnt int;
    v_discount bigint := p_original_price;
begin
    -- 1) 取出 coupon
    select * into v_coupon
      from talks_dev.coupon
     where coupon_code = p_coupon_code;
    if not found then
        raise exception 'CouponNotFound';
    end if;

    -- 2) 狀態與日期檢查
    if not v_coupon.is_active then
        raise exception 'CouponInvalid';
    end if;
    if v_now < v_coupon.valid_from or v_now > v_coupon.valid_until then
        raise exception 'CouponExpired';
    end if;

    -- 3) 全域與單用戶使用次數檢查
    if v_coupon.max_usage   is not null
    and v_coupon.used_count >= v_coupon.max_usage then
        raise exception 'CouponUsageLimit';
    end if;
    if v_coupon.per_user_limit is not null then
        select count(*) into v_used_cnt
          from talks_dev.transactions
         where "from"     = p_uid
           and coupon = p_coupon_code;
        if v_used_cnt >= v_coupon.per_user_limit then
            raise exception 'CouponUsagePerUserLimit';
        end if;
    end if;

    -- 4) 計算折扣
    case v_coupon.coupon_type
    when 'full_order' then
        v_discount := 0;
    when 'exact_amount' then
        v_discount := greatest(p_original_price - coalesce(v_coupon.amount,0), 0);
    when 'percentage' then
        v_discount := p_original_price - floor(p_original_price * coalesce(v_coupon.percentage,0) / 100);
    when 'specific_course' then
        if v_coupon.target_course = p_course_id then
            v_discount := 0;
        end if;
    end case;

    return v_discount;
end;
$$;

-- 1.2 原子性解鎖流程
create or replace function talks_dev.unlock_course(
    p_uid         uuid,
    p_course_id   int,
    p_txid        text,
    p_coupon_code text default null
)
returns table (
    success           boolean,
    course_id         int,
    uid               uuid,
    unlocked_at       timestamptz,
    cost              bigint,
    remaining_balance bigint,
    txid              text,
    created_at        timestamptz,
    coupon_used       boolean
) language plpgsql as $$
declare
    v_original_price constant bigint := 100;
    v_discount_price bigint := v_original_price;
    v_balance        bigint;
    v_new_balance    bigint;
    v_unlock_ts      timestamptz;
    v_tx_created     timestamptz;
begin
    -- 0) 確認課程存在
    if not exists(select 1 from talks_dev.courses where id = p_course_id) then
        raise exception 'CourseNotFound';
    end if;

    -- 1) 檢查是否已解鎖
    if exists(select 1 from talks_dev.user_unlocked_courses
               where talks_dev.user_unlocked_courses.uid = p_uid and talks_dev.user_unlocked_courses.course_id = p_course_id) then
        raise exception 'CourseAlreadyUnlocked';
    end if;

    -- 2) 套用優惠券
    if p_coupon_code is not null then
        v_discount_price := talks_dev.apply_coupon(
            p_uid, p_coupon_code, v_original_price, p_course_id
        );
    end if;

    -- 3) 檢查餘額
    select balance into v_balance
      from talks_dev.user_info
     where talks_dev.user_info.uid = p_uid;
    if v_balance < v_discount_price then
        raise exception 'InsufficientBalance';
    end if;

    -- 4) 建立交易（使用傳入的 p_txid）
    insert into talks_dev.transactions(
        "from", "to", value, data, coupon, txid
    ) values (
        p_uid,
        '00000000-0000-0000-0000-000000000000'::uuid,
        v_discount_price,
        jsonb_build_object(
            'course_id', p_course_id,
            'tx_type', 'course_unlock'
        ),
        p_coupon_code,
        p_txid
    )
    returning talks_dev.transactions.created_at into v_tx_created;

    -- 5) 更新餘額
    v_new_balance := v_balance - v_discount_price;
    update talks_dev.user_info
       set balance = v_new_balance
     where talks_dev.user_info.uid = p_uid;

    -- 6) 解鎖課程
    insert into talks_dev.user_unlocked_courses(
        uid, course_id, txid
    ) values (
        p_uid, p_course_id, p_txid
    )
    returning unlock_at into v_unlock_ts;

    -- 7) 更新優惠券使用次數
    if p_coupon_code is not null
    and v_discount_price < v_original_price then
        update talks_dev.coupon
           set used_count = used_count + 1,
               updated_at = now()
         where coupon_code = p_coupon_code;
    end if;

    -- 8) 回傳
    success           := true;
    course_id         := p_course_id;
    uid               := p_uid;
    unlocked_at       := v_unlock_ts;
    cost              := v_discount_price;
    remaining_balance := v_new_balance;
    txid              := p_txid;
    created_at        := v_tx_created;
    coupon_used       := (p_coupon_code is not null);
    return next;
end;
$$;
