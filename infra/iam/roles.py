import json

import pulumi
from iam.policies import chatbot_policy, container_instance_policy
from pulumi_aws import iam

config = pulumi.Config()
CONTAINER_INSTANCE_ROLE_NAME = (
    config.get("container_instance_role_name") or "app-container-instance-role"
)
CHATBOT_ROLE_NAME = config.get("chatbot_role_name") or "chatbot-role"

container_instance_role = iam.Role(
    CONTAINER_INSTANCE_ROLE_NAME,
    assume_role_policy=json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"Service": "ec2.amazonaws.com"},
                    "Action": "sts:AssumeRole",
                }
            ],
        }
    ),
)

container_instance_role_policy_attach = iam.RolePolicyAttachment(
    "container-instance-role-policy-attach",
    role=container_instance_role.name,
    policy_arn=container_instance_policy.arn,
)

chatbot_role = iam.Role(
    CHATBOT_ROLE_NAME,
    assume_role_policy=iam.get_policy_document(
        statements=[
            iam.GetPolicyDocumentStatementArgs(
                actions=["sts:AssumeRole"],
                effect="Allow",
                principals=[
                    iam.GetPolicyDocumentStatementPrincipalArgs(
                        type="Service",
                        identifiers=["chatbot.amazonaws.com"],
                    )
                ],
            )
        ]
    ).json,
)

chatbot_role_policy_attach = iam.RolePolicyAttachment(
    "chatbot-role-policy-attach",
    role=chatbot_role.name,
    policy_arn=chatbot_policy.arn,
)

pulumi.export("iam.container_instance_role_name", container_instance_role.name)
pulumi.export("iam.container_instance_role_arn", container_instance_role.arn)
