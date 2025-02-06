#!/bin/bash
set -euo pipefail

# Get the active Pulumi stack name.
ACTIVE_STACK=$(pulumi stack --show-name)
echo "Active Pulumi Stack: ${ACTIVE_STACK}"

# Prompt the user to confirm the active stack.
read -p "Is '${ACTIVE_STACK}' the correct active stack? [y/N]: " CONFIRMATION
if [[ ! "$CONFIRMATION" =~ ^[Yy]$ ]]; then
    echo "Stack confirmation failed. Aborting."
    exit 1
fi

# Determine the directory where this script resides.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Create an environment-specific certs directory.
CERTS_DIR="${SCRIPT_DIR}/certs/${ACTIVE_STACK}"
mkdir -p "${CERTS_DIR}"

# EasyRSA variables.
EASYRSA_REPO_URL="https://github.com/OpenVPN/easy-rsa.git"
# Clone the EasyRSA repo inside the environment-specific directory.
EASYRSA_DIR="${CERTS_DIR}/easy-rsa"
EASYRSA_SUBDIR="easyrsa3"
PKI_DIR="${EASYRSA_DIR}/${EASYRSA_SUBDIR}/pki"
SERVER_NAME="server"

# Clone EasyRSA if not already present.
if [ ! -d "${EASYRSA_DIR}" ]; then
    echo "Cloning Easy-RSA repository into ${EASYRSA_DIR}..."
    git clone "${EASYRSA_REPO_URL}" "${EASYRSA_DIR}"
fi

# Change to the EasyRSA directory.
cd "${EASYRSA_DIR}/${EASYRSA_SUBDIR}"

# Initialize the PKI directory if it doesn't exist.
if [ ! -d "pki" ]; then
    echo "Initializing PKI..."
    ./easyrsa init-pki
fi

# Build the CA if not already built.
if [ ! -f "pki/ca.crt" ]; then
    echo "Building CA..."
    ./easyrsa build-ca nopass
fi

# Build the server certificate if not already built.
if [ ! -f "pki/issued/${SERVER_NAME}.crt" ]; then
    echo "Building server certificate..."
    ./easyrsa build-server-full "${SERVER_NAME}" nopass
fi

# Return to the script's directory.
cd "${SCRIPT_DIR}"

# Read and copy all certificate files to CERTS_DIR
cp "${PKI_DIR}/ca.crt" "${CERTS_DIR}/ca.crt"
cp "${PKI_DIR}/issued/${SERVER_NAME}.crt" "${CERTS_DIR}/server.crt"
cp "${PKI_DIR}/private/${SERVER_NAME}.key" "${CERTS_DIR}/server.key"

# For AWS Client VPN, we only need the CA cert as the chain
cp "${PKI_DIR}/ca.crt" "${CERTS_DIR}/chain.crt"

# Read the certificate contents for Pulumi
SERVER_CERT_BODY=$(cat "${CERTS_DIR}/server.crt")
SERVER_PRIVATE_KEY=$(cat "${CERTS_DIR}/server.key")
SERVER_CERT_CHAIN=$(cat "${CERTS_DIR}/ca.crt")  # Use just the CA cert as the chain

echo "Setting Pulumi configuration values..."

# Save certificate values in Pulumi config
pulumi config set --plaintext vpn:server_cert_body -- "$SERVER_CERT_BODY"
pulumi config set --secret vpn:server_cert_private_key -- "$SERVER_PRIVATE_KEY"
pulumi config set --plaintext vpn:server_cert_chain -- "$SERVER_CERT_CHAIN"

# If on MacOS, offer to install the CA certificate
if [[ "$OSTYPE" == "darwin"* ]]; then
    echo "Would you like to install the CA certificate in your System Keychain? (requires sudo)"
    read -p "Install CA certificate? [y/N]: " INSTALL_CA
    if [[ "$INSTALL_CA" =~ ^[Yy]$ ]]; then
        echo "Installing CA certificate to System Keychain..."
        sudo security add-trusted-cert -d -r trustRoot -k "/Library/Keychains/System.keychain" "${CERTS_DIR}/ca.crt"

        # Validate the server certificate against the newly trusted CA
        echo "Validating server certificate against CA..."
        if openssl verify -CAfile "${CERTS_DIR}/ca.crt" "${CERTS_DIR}/server.crt"; then
            echo "✅ Server certificate successfully validated against CA"
        else
            echo "❌ Server certificate validation failed"
            exit 1
        fi
    else
        echo "Skipping CA certificate installation."
        echo "To install later, run:"
        echo "sudo security add-trusted-cert -d -r trustRoot -k \"/Library/Keychains/System.keychain\" \"${CERTS_DIR}/ca.crt\""
    fi
fi

echo "Certificates generated and copied to: ${CERTS_DIR}"
echo "  - CA certificate: ${CERTS_DIR}/ca.crt"
echo "  - Server certificate: ${CERTS_DIR}/server.crt"
echo "  - Server private key: ${CERTS_DIR}/server.key"
echo "Run 'pulumi up' to upload ca.crt to S3."
