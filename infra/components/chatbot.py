import pulumi_aws_native as aws_native
from iam.roles import chatbot_role
from pulumi import ComponentResource, Config, Output, ResourceOptions
from pulumi_aws import sns


class ChatbotComponent(ComponentResource):
    """
    ChatbotComponent is a Pulumi component that creates an AWS Chatbot Slack channel configuration.
    """

    def __init__(
        self, function_name: str, slack_workspace_id: str, slack_channel_id: str, opts=None
    ):
        super().__init__("pkg:index:ChatbotComponent", function_name, None, opts)

        child_opts = ResourceOptions(parent=self)
        aws_config = Config("aws")
        self.function_name = function_name
        self.slack_workspace_id = slack_workspace_id
        self.slack_channel_id = slack_channel_id

        self.function_topic = sns.Topic(f"slack-{function_name}-alerts-topic")

        self.slack_channel = aws_native.chatbot.SlackChannelConfiguration(
            resource_name=f"slack-{function_name}-channel",
            iam_role_arn=chatbot_role.arn,
            configuration_name=f"slack-{function_name}-channel",
            slack_workspace_id=slack_workspace_id,
            slack_channel_id=slack_channel_id,
            sns_topic_arns=[self.function_topic.arn],
            opts=child_opts,
        )

        self.aws_region = aws_config.require("region")

        self.register_outputs(
            {
                f"f{function_name}TopicArn": self.function_topic.arn,
                f"{function_name}SlackChannelUrl": Output.concat(
                    "https://console.aws.amazon.com/chatbot/home?region=",
                    self.aws_region,
                    "#/configuration/",
                    self.slack_channel.configuration_name,
                ),
            }
        )
