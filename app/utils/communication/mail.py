import requests
import resend
from app.utils.config import config
from app.utils.logger import logger
from app.utils.supabase import course_contribution_db, courses_db
import os
from typing import Optional, List


mail_logger = logger.getChild("mail")

with open(
    os.path.join(os.path.dirname(__file__), "email_template", "submit_finished.html"),
    "r",
    encoding="utf-8",
) as f:
    submit_finished_email_template = f.read()

with open(
    os.path.join(os.path.dirname(__file__), "email_template", "submit_approve.html"),
    "r",
    encoding="utf-8",
) as f:
    submit_approved_email_template = f.read()

with open(
    os.path.join(os.path.dirname(__file__), "email_template", "submit_rejected.html"),
    "r",
    encoding="utf-8",
) as f:
    submit_rejected_email_template = f.read()

with open(
    os.path.join(os.path.dirname(__file__), "email_template", "file_received.html"),
    "r",
    encoding="utf-8",
) as f:
    file_received_email_template = f.read()

with open(
    os.path.join(os.path.dirname(__file__), "email_template", "released.html"),
    "r",
    encoding="utf-8",
) as f:
    released_email_template = f.read()

with open(
    os.path.join(
        os.path.dirname(__file__), "email_template", "approve_notification.html"
    ),
    "r",
    encoding="utf-8",
) as f:
    approve_notification_email_template = f.read()


def send_email(
    to_email: str,
    subject: str,
    html_content: str,
    bcc_to_slack: bool = False,
    bcc_to_admin: List[str] = None,
    attachments: Optional[List[dict]] = None,
) -> bool:
    resend.api_key = config.RESEND_API_KEY

    # Handle comma-separated email addresses
    if isinstance(to_email, str):
        to_emails = [email.strip() for email in to_email.split(",") if email.strip()]
    else:
        to_emails = [to_email]

    params: resend.Emails.SendParams = {
        "from": "KMT Talks 課程小幫手 <talks@kmt.studio>",
        "to": to_emails,
        "subject": subject,
        "html": html_content,
    }

    bcc = []

    if bcc_to_slack:
        bcc.append(config.SLACK_CHANNEL_EMAIL)

    if bcc_to_admin:
        bcc.extend(bcc_to_admin)

    if bcc:
        params["bcc"] = bcc

    if attachments:
        params["attachments"] = attachments

    try:
        email = resend.Emails.send(params)
        return email
    except Exception as e:
        mail_logger.error(f"Failed to send email to {to_email}: {e}")
        return False


def send_submit_finished_email(
    contribution_uid: str, coupon_code: Optional[str] = None
):
    """
    Sends an email to the user after they have successfully submitted a contribution.
    """
    contribution_data = (
        course_contribution_db.select(
            "course_name, contributor_name, contributor_email"
        )
        .eq("contribution_uid", contribution_uid)
        .limit(1)
        .execute()
    )
    if not contribution_data.data:
        mail_logger.error(f"Contribution {contribution_uid} not found")
        return False

    course_name = contribution_data.data[0].get("course_name")
    contributor_name = contribution_data.data[0].get("contributor_name")
    contributor_email = contribution_data.data[0].get("contributor_email")

    template_vars = {
        "contributor_name": contributor_name,
        "course_name": course_name,
        "contribution_uid": contribution_uid,
        "coupon_code": coupon_code,
        "frontend_url": config.FRONTEND_URL,
    }

    html_content = submit_finished_email_template.format(**template_vars)
    email_subject = f"🎉 感謝您投稿了「{course_name}」給我們！"
    email_sent = send_email(
        contributor_email,
        email_subject,
        html_content,
        bcc_to_slack=True,
    )
    mail_logger.info(f"Sent submit finished email to {contributor_email}")
    if not email_sent:
        mail_logger.error(
            f"Failed to send submit finished email to {contributor_email}"
        )
        return False
    return email_sent


def send_submit_rejected_email(contribution_uid: str):

    mail_logger.info(f"Sending submit rejected email to {contribution_uid}")

    contribution_data = (
        course_contribution_db.select(
            "course_name, contributor_name, contributor_email"
        )
        .eq("contribution_uid", contribution_uid)
        .limit(1)
        .execute()
    )
    if not contribution_data.data:
        mail_logger.error(f"Contribution {contribution_uid} not found")
        return False

    course_name = contribution_data.data[0].get("course_name")
    contributor_name = contribution_data.data[0].get("contributor_name")
    contributor_email = contribution_data.data[0].get("contributor_email")

    html_content = submit_rejected_email_template.format(
        course_name=course_name, contributor_name=contributor_name
    )
    email_subject = f"關於「{course_name}」的投稿審核結果"
    email_sent = send_email(contributor_email, email_subject, html_content)

    mail_logger.info(f"Sent submit rejected email to {contributor_email}")
    if not email_sent:
        mail_logger.error(
            f"Failed to send submit rejected email to {contributor_email}"
        )
        return False
    return email_sent


def send_submit_approved_email(contribution_uid: str):
    contribution_data = (
        course_contribution_db.select(
            "course_name, contributor_name, contributor_email, google_drive_link"
        )
        .eq("contribution_uid", contribution_uid)
        .limit(1)
        .execute()
    )
    if not contribution_data.data:
        mail_logger.error(f"Contribution {contribution_uid} not found")
        return False

    course_name = contribution_data.data[0].get("course_name")
    contributor_name = contribution_data.data[0].get("contributor_name")
    contributor_email = contribution_data.data[0].get("contributor_email")
    google_drive_link = contribution_data.data[0].get("google_drive_link")
    contribution_url = f"{config.FRONTEND_URL}/submission/{contribution_uid}"

    html_content = submit_approved_email_template.format(
        course_name=course_name,
        contributor_name=contributor_name,
        google_drive_url=google_drive_link,
        contribution_url=contribution_url,
    )
    email_subject = f"關於「{course_name}」的投稿審核結果"

    email_sent = send_email(
        contributor_email,
        email_subject,
        html_content,
    )
    mail_logger.info(f"Sent submit approved email to {contributor_email}")
    if not email_sent:
        mail_logger.error(
            f"Failed to send submit approved email to {contributor_email}"
        )
        return False
    return email_sent


def send_file_submitted_email(contribution_uid: str):
    contribution_data = (
        course_contribution_db.select(
            "course_name, contributor_name, contributor_email"
        )
        .eq("contribution_uid", contribution_uid)
        .limit(1)
        .execute()
    )
    if not contribution_data.data:
        mail_logger.error(f"Contribution {contribution_uid} not found")
        return False

    course_name = contribution_data.data[0].get("course_name")
    contributor_name = contribution_data.data[0].get("contributor_name")
    contributor_email = contribution_data.data[0].get("contributor_email")

    html_content = file_received_email_template.format(
        course_name=course_name,
        contributor_name=contributor_name,
        frontend_url=config.FRONTEND_URL,
    )
    email_subject = f"🎉 我們已經收到「{course_name}」的課程檔案！"
    email_sent = send_email(contributor_email, email_subject, html_content)
    mail_logger.info(f"Sent file submitted email to {contributor_email}")
    if not email_sent:
        mail_logger.error(f"Failed to send file submitted email to {contributor_email}")
        return False
    return email_sent


def send_released_email(contribution_uid: str):
    contribution_data = (
        course_contribution_db.select(
            "course_id, course_name, contributor_name, contributor_email, coupons"
        )
        .eq("contribution_uid", contribution_uid)
        .limit(1)
        .execute()
    )
    if not contribution_data.data:
        mail_logger.error(f"Contribution {contribution_uid} not found")
        return False

    contribution = contribution_data.data[0]
    course_id = contribution.get("course_id")
    course_name = contribution.get("course_name")
    contributor_name = contribution.get("contributor_name")
    contributor_email = contribution.get("contributor_email")
    coupons = contribution.get("coupons")

    if not course_id:
        mail_logger.error(f"course_id not found for contribution {contribution_uid}")
        return False

    course_url = f"{config.FRONTEND_URL}/course/{course_id}"

    if not coupons or len(coupons) != 5:
        mail_logger.error(
            f"Invalid coupons for contribution {contribution_uid}: {coupons}"
        )
        return False

    template_vars = {
        "contributor_name": contributor_name,
        "course_name": course_name,
        "course_url": course_url,
        "coupon_code1": coupons[0],
        "coupon_code2": coupons[1],
        "coupon_code3": coupons[2],
        "coupon_code4": coupons[3],
        "coupon_code5": coupons[4],
    }

    html_content = released_email_template.format(**template_vars)
    email_subject = f"🎉 您的課程「{course_name}」已經上架了！"
    email_sent = send_email(
        contributor_email,
        email_subject,
        html_content,
    )
    mail_logger.info(f"Sent released email to {contributor_email}")
    if not email_sent:
        mail_logger.error(f"Failed to send released email to {contributor_email}")
        return False
    return email_sent


def send_approve_notification_email(contribution_uid: str):
    contribution_data = (
        course_contribution_db.select("course_name, contributor_email")
        .eq("contribution_uid", contribution_uid)
        .limit(1)
        .execute()
    )
    if not contribution_data.data:
        mail_logger.error(f"Contribution {contribution_uid} not found")
        return False

    course_name = contribution_data.data[0].get("course_name")
    dashboardUrl = f"{config.FRONTEND_URL}/dashboard/contributions/{contribution_uid}"
    target_email = config.APPROVED_CONTRIBUTION_NOTIFICATION_EMAIL

    html_content = approve_notification_email_template.format(
        course_name=course_name,
        dashboardUrl=dashboardUrl,
    )
    email_subject = f"請處理「{course_name}」的契約"

    # send_email now handles comma-separated emails automatically
    email_sent = send_email(
        target_email,
        email_subject,
        html_content,
    )
    mail_logger.info(f"Sent approve notification email to {target_email}")
    if not email_sent:
        mail_logger.error(f"Failed to send approve notification email to {target_email}")
        return False
    return email_sent
