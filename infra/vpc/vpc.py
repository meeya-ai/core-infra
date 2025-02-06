import ipaddress

import pulumi
import pulumi_aws as aws
from pulumi_aws import ec2
from vpc.utils import get_provided_dns_ip

config = pulumi.Config("vpc")
env = config.get("env") or pulumi.get_stack()

VPC_NAME = config.get("name") or "vpc"
VPC_CIDR = config.get("cidr") or "10.0.0.0/16"
PUBLIC_SUBNET_CIDR = ["10.0.1.0/24", "10.0.2.0/24"]
PRIVATE_SUBNET_CIDR = ["10.0.3.0/24", "10.0.4.0/24"]

VPC_DNS_RESOLVER_IP = get_provided_dns_ip(VPC_CIDR)

# Create base VPC
vpc = ec2.Vpc(
    VPC_NAME,
    cidr_block=VPC_CIDR,
    enable_dns_support=True,
    enable_dns_hostnames=True,
    tags={"Name": VPC_NAME},
)

# Internet Gateway for the VPC (allows outbound to the internet from public subnets)
igw = ec2.InternetGateway(f"{VPC_NAME}-igw", vpc_id=vpc.id, tags={"Name": f"{VPC_NAME}-igw"})

# Determine two availability zones to use (for consistency, choose default AZs)
az_info = aws.get_availability_zones(
    state="available", filters=[{"name": "opt-in-status", "values": ["opt-in-not-required"]}]
)

az_names = az_info.names[:2]  # pick first two AZs

public_subnets = []
private_subnets = []

for index, az in enumerate(az_names):
    public_subnet_name = f"{VPC_NAME}-public-subnet-{index + 1}"
    public_subnet = ec2.Subnet(
        public_subnet_name,
        vpc_id=vpc.id,
        cidr_block=PUBLIC_SUBNET_CIDR[index],
        availability_zone=az,
        map_public_ip_on_launch=True,  # instances get public IPs in this subnet
        tags={"Name": public_subnet_name},
    )
    public_subnets.append(public_subnet)

    private_subnet_name = f"{VPC_NAME}-private-subnet-{index + 1}"
    private_subnet = ec2.Subnet(
        private_subnet_name,
        vpc_id=vpc.id,
        cidr_block=PRIVATE_SUBNET_CIDR[index],
        availability_zone=az,
        map_public_ip_on_launch=False,
        tags={"Name": private_subnet_name},
    )
    private_subnets.append(private_subnet)

public_rt = ec2.RouteTable(
    f"{VPC_NAME}-public-route-table",
    vpc_id=vpc.id,
    routes=[
        ec2.RouteTableRouteArgs(
            cidr_block="0.0.0.0/0",  # default route for IPv4
            gateway_id=igw.id,  # target is the Internet Gateway
        )
    ],
    tags={"Name": f"{VPC_NAME}-public-route-table"},
)

# Associate the public route table with each public subnet
for idx, pub_subnet in enumerate(public_subnets):
    ec2.RouteTableAssociation(
        f"public-route-assoc-{idx + 1}", subnet_id=pub_subnet.id, route_table_id=public_rt.id
    )

# Create a route table for private subnets (NAT route will be added after NAT Gateway creation)
private_rt = ec2.RouteTable(
    "private-route-table", vpc_id=vpc.id, tags={"Name": f"{VPC_NAME}-private-route-table"}
)

# (We'll add the 0.0.0.0/0 route to NAT after creating the NAT Gateway)
for idx, priv_subnet in enumerate(private_subnets):
    ec2.RouteTableAssociation(
        f"{VPC_NAME}-priv-rt-assoc-{idx + 1}",
        subnet_id=priv_subnet.id,
        route_table_id=private_rt.id,
    )

nat_eip = ec2.Eip(f"{VPC_NAME}-nat-eip", domain="vpc", tags={"Name": f"{VPC_NAME}-nat-eip"})

nat_gw = ec2.NatGateway(
    f"{VPC_NAME}-nat-gateway",
    allocation_id=nat_eip.id,
    subnet_id=public_subnets[0].id,  # place NAT in the first public subnet/AZ
    tags={"Name": f"{VPC_NAME}-natgw"},
)

nat_route = ec2.Route(
    f"{VPC_NAME}-private-default-route",
    route_table_id=private_rt.id,
    destination_cidr_block="0.0.0.0/0",
    nat_gateway_id=nat_gw.id,
)

pulumi.export("vpc.dns_resolver_ip", VPC_DNS_RESOLVER_IP)
pulumi.export("vpc.vpc_id", vpc.id)
pulumi.export("vpc.public_subnet_ids", [pub.id for pub in public_subnets])
pulumi.export("vpc.private_subnet_ids", [priv.id for priv in private_subnets])
pulumi.export("vpc.nat_gateway_id", nat_gw.id)
