import json

import pulumi
from pulumi import Config
from pulumi_aws import iam

config = Config("iam")
CONTAINER_INSTANCE_POLICY_NAME = (
    config.get("container_instance_policy_name") or "app-container-instance-policy"
)
CHATBOT_POLICY_NAME = config.get("chatbot_policy_name") or "chatbot-policy"

container_instance_policy = iam.Policy(
    CONTAINER_INSTANCE_POLICY_NAME,
    policy=json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Action": [
                        "ssm:GetParameter",
                        "ssm:GetParameters",
                        "ssm:GetParametersByPath",
                        "ssm:DescribeParameters",
                    ],
                    "Resource": "*",
                },
                {"Effect": "Allow", "Action": ["kms:Decrypt", "kms:Encrypt"], "Resource": "*"},
                {
                    "Effect": "Allow",
                    "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
                    "Resource": "arn:aws:logs:*:*:*",
                },
            ],
        }
    ),
)

chatbot_policy = iam.Policy(
    CHATBOT_POLICY_NAME,
    policy=json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Sid": "CloudWatchReadOnlyAccess",
                    "Effect": "Allow",
                    "Action": ["cloudwatch:Describe*", "cloudwatch:Get*", "cloudwatch:List*"],
                    "Resource": "*",
                },
                {
                    "Sid": "ResourceExplorerReadOnlyAccess",
                    "Effect": "Allow",
                    "Action": [
                        "resource-explorer-2:Get*",
                        "resource-explorer-2:List*",
                        "resource-explorer-2:Search",
                        "resource-explorer-2:BatchGetView",
                        "ec2:DescribeRegions",
                        "ram:ListResources",
                        "ram:GetResourceShares",
                        "organizations:DescribeOrganization",
                    ],
                    "Resource": "*",
                },
                {"Sid": "SNSFullAccess", "Effect": "Allow", "Action": "sns:*", "Resource": "*"},
            ],
        }
    ),
)

pulumi.export("iam.container_instance_policy_arn", container_instance_policy.arn)
pulumi.export("iam.chatbot_policy_arn", chatbot_policy.arn)
