import pulumi
import pulumi_aws as aws
import pulumi_random as random

# Import VPC and subnet resources from the provided VPC file
from vpc import PRIVATE_SUBNET_CIDR, private_subnets, vpc

# Read MQ-specific configuration from the "mq" namespace.
config = pulumi.Config("mq")
NAME = config.get("name") or "rabbitmq"
INSTANCE_TYPE = config.require("instance-type")  # e.g., "mq.t3.micro"
RABBITMQ_VERSION = config.get("rabbitmq-version") or "3.13"

# Allow the user to choose cluster mode via configuration.
# By default, cluster mode is disabled (i.e. SINGLE_INSTANCE).
ENABLE_CLUSTER_MODE = config.get_bool("enable-cluster-mode") or False

# Set the deployment mode based on the flag.
DEPLOYMENT_MODE = "CLUSTER_MULTI_AZ" if ENABLE_CLUSTER_MODE else "SINGLE_INSTANCE"

mq_security_group = aws.ec2.SecurityGroup(
    "mq-security-group",
    vpc_id=vpc.id,
    ingress=[
        # Allow traffic from both private subnets
        {
            "protocol": "-1",  # All traffic
            "from_port": 0,
            "to_port": 0,
            "cidr_blocks": PRIVATE_SUBNET_CIDR,  # ["10.0.3.0/24", "10.0.4.0/24"]
            "description": "Allow all traffic from private subnets"
        }
    ],
    egress=[
        {
            "protocol": "-1",
            "from_port": 0,
            "to_port": 0,
            "cidr_blocks": ["0.0.0.0/0"],
            "description": "Allow all outbound traffic"
        }
    ],
    tags={
        "Name": f"{NAME}-mq-security-group"
    }
)

# Generate a random, complex password for the RabbitMQ user "meeya-dev"
broker_password = random.RandomPassword(
    f"{NAME}-broker-password",
    length=16,
    special=True,
    # Allowed special characters (exclude commas, colons, equals, etc.)
    override_special="!#$%&*()-_+[]{}<>?@",
    min_upper=1,
    min_lower=1,
    min_numeric=1,
    min_special=1,
)

# Create the Amazon MQ for RabbitMQ broker.
rabbitmq_broker = aws.mq.Broker(
    f"{NAME}-broker",
    broker_name=NAME,
    engine_type="RabbitMQ",
    engine_version=RABBITMQ_VERSION,  # Specify a supported RabbitMQ engine version
    host_instance_type=INSTANCE_TYPE,  # Read from config (e.g., mq.t3.micro)
    security_groups=[mq_security_group.id],
    # Deploy the broker into the private subnets (extracted from the VPC module)
    subnet_ids=[private_subnets[0].id],
    publicly_accessible=False,  # Broker is not accessible from the public internet
    deployment_mode=DEPLOYMENT_MODE,  # SINGLE_INSTANCE or CLUSTER_MULTI_AZ based on config
    auto_minor_version_upgrade=True,  # Allow automatic minor engine upgrades
    users=[
        aws.mq.BrokerUserArgs(
            username="meeya-dev", password=broker_password.result  # Use the generated password
        )
    ],
)

# Export the AMQP endpoint from the broker.
# The endpoint is found within the broker's instances; we select the first endpoint.
amqp_endpoint = rabbitmq_broker.instances.apply(
    lambda instances: (
        instances[0]["endpoints"][0] if instances and instances[0]["endpoints"] else None
    )
)

pulumi.export("mq.broker_id", rabbitmq_broker.id)
pulumi.export("mq.broker_arn", rabbitmq_broker.arn)
pulumi.export("mq.amqp_endpoint", pulumi.Output.secret(amqp_endpoint))
pulumi.export("mq.broker_username", "meeya-dev")
pulumi.export("mq.broker_password", pulumi.Output.secret(broker_password.result))
pulumi.export("mq.deployment_mode", DEPLOYMENT_MODE)
