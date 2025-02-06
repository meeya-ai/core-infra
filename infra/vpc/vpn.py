import pulumi
import pulumi_aws as aws
from pulumi_aws import acm, iam
from s3 import keys_bucket

from vpc import VPC_DNS_RESOLVER_IP, VPC_NAME, private_subnets, vpc
from vpc.utils import fetch_saml_metadata

# Read configuration values
config = pulumi.Config("vpn")
env = config.get("env") or pulumi.get_stack()
IS_PROD = env.lower() == "prod"

# SAML metadata URL and client CIDR block
VPN_SAML_METADATA_URL = config.require_secret("saml_metadata_url")
VPN_SELF_SERVICE_SAML_METADATA_URL = config.require_secret("self_service_saml_metadata_url")

CLIENT_CIDR_BLOCK = config.get("client_cidr_block") or "172.16.0.0/22"

# Retrieve certificate values from config
SERVER_CERT_BODY = config.require("server_cert_body")
SERVER_CERT_PRIVATE_KEY = config.require_secret("server_cert_private_key")
SERVER_CERT_CHAIN = config.require("server_cert_chain")

# Import the server certificate into ACM
server_cert = acm.Certificate(
    "vpn-server-cert-acm",
    certificate_body=SERVER_CERT_BODY,
    private_key=SERVER_CERT_PRIVATE_KEY,
    certificate_chain=SERVER_CERT_CHAIN,
    tags={"Name": f"{VPC_NAME}-vpn-server-cert"},
)

# Fetch the SAML metadata document from the secret URL
saml_metadata_auth = VPN_SAML_METADATA_URL.apply(
    lambda url: fetch_saml_metadata(url)
)

saml_metadata_self_service = VPN_SELF_SERVICE_SAML_METADATA_URL.apply(
    lambda url: fetch_saml_metadata(url)
)

# Create an IAM SAML Provider using the fetched metadata
sso_idp = iam.SamlProvider(
    "vpn-saml-provider", saml_metadata_document=saml_metadata_auth, name=f"{VPC_NAME}-clientvpn-sso"
)

self_service_idp = iam.SamlProvider(
    "vpn-self-service-saml-provider",
    saml_metadata_document=saml_metadata_self_service,
    name=f"{VPC_NAME}-clientvpn-self-service-sso",
)

# Create a security group for the Client VPN endpoint
vpn_sg = aws.ec2.SecurityGroup(
    "vpn-security-group",
    vpc_id=vpc.id,
    description="Security group for Client VPN endpoint",
    ingress=[
        {
            "protocol": "tcp",
            "from_port": 443,
            "to_port": 443,
            "cidr_blocks": ["0.0.0.0/0"],
        }
    ],
    egress=[
        {
            "protocol": "-1",
            "from_port": 0,
            "to_port": 0,
            "cidr_blocks": ["0.0.0.0/0"],
        }
    ],
)

# CloudWatch Log Group and Log Stream for VPN connection logs
vpn_log_group = aws.cloudwatch.LogGroup(
    "vpn-log-group",
    name=f"{VPC_NAME}-vpn-log-group",
    retention_in_days=14,
    tags={"Name": f"{VPC_NAME}-vpn-log-group"},
)

vpn_log_stream = aws.cloudwatch.LogStream(
    "vpn-log-stream",
    log_group_name=vpn_log_group.name,
    name=f"{VPC_NAME}-vpn-log-stream",
)

# Create the Client VPN endpoint
client_vpn = aws.ec2clientvpn.Endpoint(
    "client-vpn-endpoint",
    description=f"{env.capitalize()} Client VPN with SSO and federated authentication",
    server_certificate_arn=server_cert.arn,
    client_cidr_block=CLIENT_CIDR_BLOCK,
    connection_log_options=aws.ec2clientvpn.EndpointConnectionLogOptionsArgs(
        enabled=True,
        cloudwatch_log_group=vpn_log_group.name,
        cloudwatch_log_stream=vpn_log_stream.name,
    ),
    dns_servers=[
        VPC_DNS_RESOLVER_IP,
    ],
    self_service_portal="enabled",
    authentication_options=[
        aws.ec2clientvpn.EndpointAuthenticationOptionArgs(
            type="federated-authentication",
            saml_provider_arn=sso_idp.arn,
            self_service_saml_provider_arn=self_service_idp.arn,
        )
    ],
    client_login_banner_options=aws.ec2clientvpn.EndpointClientLoginBannerOptionsArgs(
        banner_text=f"Meeya AI VPN – {env} environment"
    ),
    split_tunnel=True,
    security_group_ids=[vpn_sg.id],
    vpc_id=vpc.id,
    tags={"Name": f"{VPC_NAME}-client-vpn"},
)

# Associate the Client VPN endpoint with one of the private subnets
vpn_assoc = aws.ec2clientvpn.NetworkAssociation(
    "client-vpn-network-assoc",
    client_vpn_endpoint_id=client_vpn.id,
    subnet_id=private_subnets[0].id,
)

# Create an authorization rule to allow SSO users to access the VPC
vpn_auth_rule = aws.ec2clientvpn.AuthorizationRule(
    "client-vpn-saml-auth-rule",
    client_vpn_endpoint_id=client_vpn.id,
    target_network_cidr=vpc.cidr_block,
    authorize_all_groups=True,
    description="Authorize all SSO users to access the VPC",
)

# Upload the CA to S3
bucket_object = aws.s3.BucketObject(
    "vpn-ca-crt",
    key="vpn/ca.crt",  # Store the CA certificate under "vpn/ca.crt
    bucket=keys_bucket.id,
    source=pulumi.FileAsset(f"certs/certs/{env}/ca.crt"),
    content_type="application/x-x509-ca-cert",
    server_side_encryption="AES256"
)

# Export the Client VPN endpoint ID
pulumi.export("vpn.client_vpn_endpoint_id", client_vpn.id)
