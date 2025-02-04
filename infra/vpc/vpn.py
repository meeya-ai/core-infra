import pulumi
import pulumi_aws as aws
import pulumi_tls as tls
import requests
from pulumi_aws import acm, iam
from vpc import VPC_NAME, private_subnets, vpc

config = pulumi.Config("vpn")
env = config.get("env") or pulumi.get_stack()

IS_PROD = env.lower() == "prod"

SAML_METADATA_URL = config.require_secret("saml_metadata_url")
CLIENT_CIDR_BLOCK = config.get("client_cidr_block") or "172.16.0.0/22"


def fetch_metadata(url: str) -> str:
    print(f"Fetching SAML metadata from {url}")
    response = requests.get(url)
    response.raise_for_status()
    return response.text


server_key = tls.PrivateKey(
    "vpn-server-key",
    algorithm="RSA",
    rsa_bits=2048,
)

# Create a self-signed certificate.
server_self_signed_cert = tls.SelfSignedCert(
    "vpn-server-cert",
    private_key_pem=server_key.private_key_pem,
    validity_period_hours=8760,
    dns_names=["vpn.meeya.ai"],
    subject={
        "common_name": "vpn.meeya.ai",
        "organization": "Meeya AI",
    },
    allowed_uses=[
        "key_encipherment",
        "digital_signature",
        "server_auth",
    ],
)

# Import the self-signed certificate into ACM.
server_cert = acm.Certificate(
    "vpn-server-cert-acm",
    certificate_body=server_self_signed_cert.cert_pem,
    private_key=server_key.private_key_pem,
    certificate_chain=server_self_signed_cert.cert_pem,
    tags={"Name": f"{VPC_NAME}-vpn-server-cert"},
)

# Use the secret SAML metadata URL to fetch the metadata document.
saml_metadata = SAML_METADATA_URL.apply(lambda url: fetch_metadata(url))

# Create an IAM SAML Provider resource using the fetched metadata.
sso_idp = iam.SamlProvider(
    "vpn-saml-provider", saml_metadata_document=saml_metadata, name=f"{VPC_NAME}-clientvpn-sso"
)

# Create a security group for the Client VPN endpoint.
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

client_vpn = aws.ec2clientvpn.Endpoint(
    "client-vpn-endpoint",
    description=f"{env.capitalize()} Client VPN with SSO",
    server_certificate_arn=server_cert.arn,
    client_cidr_block=CLIENT_CIDR_BLOCK,
    connection_log_options=aws.ec2clientvpn.EndpointConnectionLogOptionsArgs(
        enabled=True,
        cloudwatch_log_group=f"/aws/ec2/client-vpn-logs-{env}",
        cloudwatch_log_stream=f"{VPC_NAME}-client-vpn",
    ),
    authentication_options=[
        aws.ec2clientvpn.EndpointAuthenticationOptionArgs(
            type="federated-authentication",
            saml_provider_arn=sso_idp.arn,
        )
    ],
    split_tunnel=True,
    security_group_ids=[vpn_sg.id],  # Provide at least one security group ID
    vpc_id=vpc.id,
    tags={"Name": f"{VPC_NAME}-client-vpn"},
)

vpn_assoc = aws.ec2clientvpn.NetworkAssociation(
    "client-vpn-network-assoc",
    client_vpn_endpoint_id=client_vpn.id,
    subnet_id=private_subnets[0].id,
)

vpn_auth_rule = aws.ec2clientvpn.AuthorizationRule(
    "client-vpn-saml-auth-rule",
    client_vpn_endpoint_id=client_vpn.id,
    target_network_cidr=vpc.cidr_block,
    authorize_all_groups=True,
    description="Authorize all SSO users to access the VPC",
)

pulumi.export("vpn.client_vpn_endpoint_id", client_vpn.id)
