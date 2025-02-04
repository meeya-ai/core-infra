import pulumi
from chatbot.billing_chatbot import billing_chatbot
from pulumi_aws import cloudwatch

cloudwatch_config = pulumi.Config("cloudwatch")

low_billing_alarm_threshold = cloudwatch_config.get_float("low_billing_alarm_threshold") or 250.0
high_billing_alarm_threshold = cloudwatch_config.get_float("high_billing_alarm_threshold") or 500.0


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


low_billing_alarm = make_monthly_billing_alarm("low", low_billing_alarm_threshold)
high_billing_alarm = make_monthly_billing_alarm("high", high_billing_alarm_threshold)
