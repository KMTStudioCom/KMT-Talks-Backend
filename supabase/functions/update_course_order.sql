CREATE OR REPLACE FUNCTION talks_dev.update_content_order(input_course_id int, content_updates jsonb)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  content record;
  orders int[];
  min_order int;
  max_order int;
  num_orders int;
BEGIN
  -- 逐個更新 content 的 order
  FOR content IN SELECT * FROM jsonb_to_recordset(content_updates) AS x(content_id int, new_order int) LOOP
    UPDATE contents
    SET "order" = content.new_order
    WHERE id = content.content_id AND contents.course_id = input_course_id;
  END LOOP;

  -- 檢查更新後的所有 order 是否連續且沒有重覆
  SELECT array_agg("order" ORDER BY "order") INTO orders
  FROM contents
  WHERE contents.course_id = input_course_id;

  -- 檢查是否有重複的 order
  IF array_length(orders, 1) != array_length(ARRAY(SELECT DISTINCT unnest(orders)), 1) THEN
    RAISE EXCEPTION 'Duplicate order values found';
  END IF;

  -- 檢查 order 是否連續
  SELECT MIN("order"), MAX("order"), COUNT(*) INTO min_order, max_order, num_orders
  FROM contents
  WHERE contents.course_id = input_course_id;

  IF max_order - min_order + 1 != num_orders THEN
    RAISE EXCEPTION 'Order values are not consecutive';
  END IF;

EXCEPTION
  WHEN OTHERS THEN
    RAISE EXCEPTION 'Transaction failed: %', SQLERRM;
END;
$$;