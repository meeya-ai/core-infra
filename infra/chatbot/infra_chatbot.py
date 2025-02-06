import pulumi
from components.chatbot import ChatbotComponent

aws_config = pulumi.Config("aws")
config = pulumi.Config("chatbot")

infra_chatbot = ChatbotComponent(
    function_name="infra",
    slack_workspace_id=config.require("infra_slack_workspace_id"),
    slack_channel_id=config.require("infra_slack_channel_id"),
)

pulumi.export("chatbot.infra_sns_topic_arn", infra_chatbot.function_topic.arn)
pulumi.export(
    "chatbot.infra_slack_channel_url",
    pulumi.Output.concat(
        "https://console.aws.amazon.com/chatbot/home?region=",
        aws_config.require("region"),
        "#/configuration/",
        infra_chatbot.slack_channel.configuration_name,
    ),
)
