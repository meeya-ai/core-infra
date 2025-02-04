import pulumi
import pulumi_aws as aws
import pulumi_random as random

# Import VPC and subnet resources from the provided VPC file
from vpc import private_subnets, vpc

# Read MQ-specific configuration from the "mq" namespace.
config = pulumi.Config("mq")
name = config.get("name") or "rabbitmq"
instance_type = config.require("instance-type")  # e.g., "mq.t3.micro"

# Allow the user to choose cluster mode via configuration.
# By default, cluster mode is disabled (i.e. SINGLE_INSTANCE).
enable_cluster_mode = config.get_bool("enable-cluster-mode") or False

# Set the deployment mode based on the flag.
deployment_mode = "CLUSTER_MULTI_AZ" if enable_cluster_mode else "SINGLE_INSTANCE"

broker_sg = aws.ec2.SecurityGroup(
    f"{name}-broker-sg",
    description="Security group for RabbitMQ broker (allow AMQP over TLS on port 5671)",
    vpc_id=vpc.id,
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            protocol="tcp",
            from_port=5671,
            to_port=5671,
            cidr_blocks=[vpc.cidr_block],  # restrict access to within the VPC
        )
    ],
    egress=[
        aws.ec2.SecurityGroupEgressArgs(
            protocol="-1",
            from_port=0,
            to_port=0,
            cidr_blocks=["0.0.0.0/0"],
        )
    ],
)

# Generate a random, complex password for the RabbitMQ user "meeya-dev"
broker_password = random.RandomPassword(
    f"{name}-broker-password",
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
    f"{name}-broker",
    broker_name=name,
    engine_type="RabbitMQ",
    engine_version="3.11.11",  # Specify a supported RabbitMQ engine version
    host_instance_type=instance_type,  # Read from config (e.g., mq.t3.micro)
    security_groups=[broker_sg.id],
    # Deploy the broker into the private subnets (extracted from the VPC module)
    subnet_ids=[s.id for s in private_subnets],
    publicly_accessible=False,  # Broker is not accessible from the public internet
    deployment_mode=deployment_mode,  # SINGLE_INSTANCE or CLUSTER_MULTI_AZ based on config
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
    lambda instances: instances[0]["endpoints"][0]
    if instances and instances[0]["endpoints"]
    else None
)

# Export outputs:
pulumi.export("mq.broker_id", rabbitmq_broker.id)
pulumi.export("mq.broker_arn", rabbitmq_broker.arn)
pulumi.export("mq.amqp_endpoint", amqp_endpoint)
pulumi.export("mq.broker_username", "meeya-dev")
pulumi.export("mq.broker_password", pulumi.Output.secret(broker_password.result))
pulumi.export("mq.deployment_mode", deployment_mode)
