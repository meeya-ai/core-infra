import pulumi
from chatbot.billing_chatbot import billing_chatbot
from pulumi_aws import cloudwatch

cloudwatch_config = pulumi.Config("cloudwatch")

LOW_BILLING_ALARM_THRESHOLD = cloudwatch_config.require_float("low_billing_alarm_threshold")
HIGH_BILLING_ALARM_THRESHOLD = cloudwatch_config.require_float("high_billing_alarm_threshold")


def make_monthly_billing_alarm(name: str, threshold: float) -> cloudwatch.MetricAlarm:
    return cloudwatch.MetricAlarm(
        resource_name=f"{name}-billing-alarm",
        comparison_operator="GreaterThanThreshold",
        evaluation_periods=1,
        metric_name="EstimatedCharges",
        namespace="AWS/Billing",
        period=21600,
        statistic="Maximum",
        threshold=threshold,
        alarm_actions=[billing_chatbot.function_topic.arn],
        dimensions={"Currency": "USD"},
    )


low_billing_alarm = make_monthly_billing_alarm("low", LOW_BILLING_ALARM_THRESHOLD)
high_billing_alarm = make_monthly_billing_alarm("high", HIGH_BILLING_ALARM_THRESHOLD)

pulumi.export("cloudwatch.low_billing_alarm_arn", low_billing_alarm.arn)
pulumi.export("cloudwatch.high_billing_alarm_arn", high_billing_alarm.arn)
