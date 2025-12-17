"""
SQL queries for collecting user-specific Synapse challenge and submission data.
"""

from datetime import datetime


def query_user_evaluations_created(user_id, start_date, end_date):
    """Return count of evaluations created by a user."""
    return f"""
    SELECT
        COUNT(return_object_id) AS queues_created
    FROM synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    """


def query_user_submissions_submitted(user_id, start_date, end_date):
    """Return count of submissions submitted by a user across all challenges."""
    return f"""
    SELECT
        COUNT(return_object_id) AS submissions_count
    FROM synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    """


def query_user_submissions_by_hour(
    user_id, start_date, end_date, timezone="America/Chicago"
):
    """Return submission activity breakdown by hour of day in the specified timezone."""
    return f"""
    SELECT
        DATE_PART('hour', CONVERT_TIMEZONE('UTC', '{timezone}', timestamp)) AS hour_of_day,
        COUNT(*) AS submission_count,
        COUNT(DISTINCT return_object_id) AS unique_submissions
    FROM
        synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    GROUP BY
        DATE_PART('hour', CONVERT_TIMEZONE('UTC', '{timezone}', timestamp))
    ORDER BY hour_of_day
    """


def query_user_submissions_by_month(user_id, start_date, end_date):
    """Return monthly submission activity summary."""
    return f"""
    SELECT
        DATE_TRUNC('month', record_date) AS month,
        COUNT(DISTINCT DATE(record_date)) AS active_days,
        COUNT(*) AS submissions_count,
        COUNT(DISTINCT return_object_id) AS unique_submissions
    FROM synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    GROUP BY
        DATE_TRUNC('month', record_date)
    ORDER BY 
        month
    """


def query_user_submissions_by_date(user_id, start_date, end_date):
    """Return daily submission counts for heatmap visualization."""
    return f"""
    SELECT
        DATE(record_date) AS submission_date,
        COUNT(*) AS submission_count
    FROM
        synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    GROUP BY
        DATE(record_date)
    ORDER BY
        submission_date
    """


def query_user_submission_time_patterns(
    user_id, start_date, end_date, timezone="America/Chicago"
):
    """Return time-based submission patterns (night owl, early bird, weekday vs weekend) in the specified timezone."""
    return f"""
    WITH submission_times AS (
        SELECT
            CONVERT_TIMEZONE('UTC', '{timezone}', timestamp) AS local_timestamp,
            DATE_PART('hour', CONVERT_TIMEZONE('UTC', '{timezone}', timestamp)) AS hour_of_day,
            DAYOFWEEK(CONVERT_TIMEZONE('UTC', '{timezone}', timestamp)) AS day_of_week
        FROM
            synapse_data_warehouse.synapse_event.access_event
        WHERE
            normalized_method_signature = 'POST /evaluation/submission'
            AND response_status = 201
            AND user_id = {user_id}
            AND record_date BETWEEN '{start_date}' AND '{end_date}'
    )
    SELECT
        COUNT(*) AS total_submissions,
        SUM(CASE WHEN hour_of_day >= 18 OR hour_of_day < 6 THEN 1 ELSE 0 END) AS night_submissions,
        SUM(CASE WHEN hour_of_day >= 5 AND hour_of_day < 9 THEN 1 ELSE 0 END) AS early_submissions,
        SUM(CASE WHEN day_of_week IN (0, 6) THEN 1 ELSE 0 END) AS weekend_submissions,
        SUM(CASE WHEN day_of_week NOT IN (0, 6) THEN 1 ELSE 0 END) AS weekday_submissions
    FROM submission_times
    """


def query_user_first_submission(user_id, start_date, end_date):
    """Return the first submission of the year."""
    return f"""
    SELECT
        ae.record_date AS first_submission_date,
        ae.return_object_id AS submission_id,
        ae.stack AS evaluation_id
    FROM
        synapse_data_warehouse.synapse_event.access_event ae
    WHERE
        ae.normalized_method_signature = 'POST /evaluation/submission'
        AND ae.response_status = 201
        AND ae.user_id = {user_id}
        AND ae.record_date BETWEEN '{start_date}' AND '{end_date}'
    ORDER BY
        ae.record_date ASC
    LIMIT 1
    """


def query_user_busiest_submission_day(user_id, start_date, end_date):
    """Return the user's busiest submission day of the year."""
    return f"""
    SELECT
        DATE(record_date) AS busiest_date,
        COUNT(*) AS submission_count,
        COUNT(DISTINCT return_object_id) AS unique_submissions,
        COUNT(DISTINCT stack) AS evaluations_submitted_to
    FROM
        synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    GROUP BY
        DATE(record_date)
    ORDER BY
        submission_count DESC
    LIMIT 1
    """


def query_user_submission_streak(user_id, start_date, end_date):
    """Return information about the user's longest submission streak."""
    return f"""
    WITH submission_dates AS (
        SELECT DISTINCT
            DATE(record_date) AS submission_date
        FROM
            synapse_data_warehouse.synapse_event.access_event
        WHERE
            normalized_method_signature = 'POST /evaluation/submission'
            AND response_status = 201
            AND user_id = {user_id}
            AND record_date BETWEEN '{start_date}' AND '{end_date}'
    ),
    date_diffs AS (
        SELECT
            submission_date,
            submission_date - LAG(submission_date, 1) OVER (ORDER BY submission_date) AS days_since_last
        FROM submission_dates
    ),
    streak_groups AS (
        SELECT
            submission_date,
            SUM(CASE WHEN days_since_last = 1 OR days_since_last IS NULL THEN 0 ELSE 1 END) 
                OVER (ORDER BY submission_date) AS streak_group
        FROM date_diffs
    ),
    streak_lengths AS (
        SELECT
            streak_group,
            COUNT(*) AS streak_length,
            MIN(submission_date) AS streak_start,
            MAX(submission_date) AS streak_end
        FROM streak_groups
        GROUP BY streak_group
    )
    SELECT
        MAX(streak_length) AS longest_streak_days,
        streak_start AS longest_streak_start,
        streak_end AS longest_streak_end
    FROM streak_lengths
    WHERE streak_length = (SELECT MAX(streak_length) FROM streak_lengths)
    LIMIT 1
    """


def query_user_active_submission_days(user_id, start_date, end_date):
    """Return number of distinct days a user submitted to challenges."""
    return f"""
    SELECT
        COUNT(DISTINCT DATE(record_date)) AS active_submission_days
    FROM
        synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    """


def query_platform_submission_ranking(user_id, start_date, end_date):
    """Return the user's ranking among all challenge participants."""
    return f"""
    WITH user_totals AS (
        SELECT
            user_id,
            COUNT(DISTINCT return_object_id) AS total_submissions
        FROM
            synapse_data_warehouse.synapse_event.access_event
        WHERE
            normalized_method_signature = 'POST /evaluation/submission'
            AND response_status = 201
            AND record_date BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY
            user_id
    ),
    ranked_users AS (
        SELECT
            user_id,
            total_submissions,
            PERCENT_RANK() OVER (ORDER BY total_submissions DESC) AS percentile_rank
        FROM user_totals
    )
    SELECT
        user_id,
        total_submissions,
        percentile_rank,
        (SELECT COUNT(*) FROM user_totals) AS total_participants
    FROM ranked_users
    WHERE user_id = {user_id}
    """


def query_user_evaluation_participation(user_id, start_date, end_date, limit=10):
    """Return evaluations the user participated in with submission counts."""
    return f"""
    SELECT
        stack AS evaluation_id,
        COUNT(DISTINCT return_object_id) AS submission_count,
        MIN(record_date) AS first_submission,
        MAX(record_date) AS last_submission,
        COUNT(DISTINCT DATE(record_date)) AS active_days
    FROM
        synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    GROUP BY
        stack
    ORDER BY
        submission_count DESC, active_days DESC
    LIMIT {limit}
    """


def query_user_most_active_evaluation(user_id, start_date, end_date):
    """Return the evaluation where user was most active."""
    return f"""
    SELECT
        stack AS evaluation_id,
        COUNT(DISTINCT return_object_id) AS submission_count,
        COUNT(DISTINCT DATE(record_date)) AS active_days
    FROM
        synapse_data_warehouse.synapse_event.access_event
    WHERE
        normalized_method_signature = 'POST /evaluation/submission'
        AND response_status = 201
        AND user_id = {user_id}
        AND record_date BETWEEN '{start_date}' AND '{end_date}'
    GROUP BY
        stack
    ORDER BY
        submission_count DESC, active_days DESC
    LIMIT 1
    """
