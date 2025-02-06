import pulumi
from components.chatbot import ChatbotComponent

aws_config = pulumi.Config("aws")
config = pulumi.Config("chatbot")

billing_chatbot = ChatbotComponent(
    function_name="billing",
    slack_workspace_id=config.require("billing_slack_workspace_id"),
    slack_channel_id=config.require("billing_slack_channel_id"),
)

pulumi.export("chatbot.billing_sns_topic_arn", billing_chatbot.function_topic.arn)
pulumi.export(
    "chatbot.billing_slack_channel_url",
    pulumi.Output.concat(
        "https://console.aws.amazon.com/chatbot/home?region=",
        aws_config.require("region"),
        "#/configuration/",
        billing_chatbot.slack_channel.configuration_name,
    ),
)
