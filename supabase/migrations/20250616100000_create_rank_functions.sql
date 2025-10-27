-- Function to get content view rank with pagination
CREATE OR REPLACE FUNCTION talks_dev.get_content_view_rank(
    start_date date,
    end_date date,
    page_limit int,
    page_offset int
)
RETURNS TABLE(content_id bigint, total_minutes bigint, title text, thumbnail_uri text) AS $$
BEGIN
    RETURN QUERY
    SELECT
        c.id as content_id,
        SUM(cvm.minutes)::bigint AS total_minutes,
        c.title::text,
        COALESCE(c.thumbnail_uri, '')::text
    FROM
        talks_dev.content_view_mins cvm
    JOIN
        talks_dev.contents c ON cvm.content_id::text = c.data
    WHERE
        cvm.date >= start_date AND cvm.date <= end_date
    GROUP BY
        c.id, c.title, c.thumbnail_uri
    ORDER BY
        total_minutes DESC
    LIMIT page_limit
    OFFSET page_offset;
END;
$$ LANGUAGE plpgsql;

-- Function to get total count for content view rank
CREATE OR REPLACE FUNCTION talks_dev.get_content_view_rank_count(
    start_date date,
    end_date date
)
RETURNS integer AS $$
DECLARE
    total_count integer;
BEGIN
    SELECT
        count(*)::integer INTO total_count
    FROM (
        SELECT
            c.id
        FROM
            talks_dev.content_view_mins cvm
        JOIN
            talks_dev.contents c ON cvm.content_id::text = c.data
        WHERE
            cvm.date >= start_date AND cvm.date <= end_date
        GROUP BY
            c.id
    ) as grouped_contents;

    RETURN total_count;
END;
$$ LANGUAGE plpgsql;

-- Function to get course view rank with pagination
CREATE OR REPLACE FUNCTION talks_dev.get_course_view_rank(
    start_date date,
    end_date date,
    page_limit int,
    page_offset int
)
RETURNS TABLE(course_id bigint, total_minutes bigint, name text, banner_uri text) AS $$
BEGIN
    RETURN QUERY
    SELECT
        cs.id as course_id,
        SUM(cvm.minutes)::bigint AS total_minutes,
        cs.name::text,
        COALESCE(cs.banner_uri, '')::text
    FROM
        talks_dev.content_view_mins cvm
    JOIN
        talks_dev.contents c ON cvm.content_id::text = c.data
    JOIN
        talks_dev.courses cs ON c.course_id = cs.id
    WHERE
        cvm.date >= start_date AND cvm.date <= end_date
    GROUP BY
        cs.id, cs.name, cs.banner_uri
    ORDER BY
        total_minutes DESC
    LIMIT page_limit
    OFFSET page_offset;
END;
$$ LANGUAGE plpgsql;

-- Function to get total count for course view rank
CREATE OR REPLACE FUNCTION talks_dev.get_course_view_rank_count(
    start_date date,
    end_date date
)
RETURNS integer AS $$
DECLARE
    total_count integer;
BEGIN
    SELECT
        count(*)::integer INTO total_count
    FROM (
        SELECT
            cs.id
        FROM
            talks_dev.content_view_mins cvm
        JOIN
            talks_dev.contents c ON cvm.content_id::text = c.data
        JOIN
            talks_dev.courses cs ON c.course_id = cs.id
        WHERE
            cvm.date >= start_date AND cvm.date <= end_date
        GROUP BY
            cs.id
    ) as grouped_courses;

    RETURN total_count;
END;
$$ LANGUAGE plpgsql; 