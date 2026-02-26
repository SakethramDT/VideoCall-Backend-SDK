# import structlog
# from jose import jwt, JWTError

# from app.core.config.models import TenantConfig

# logger = structlog.get_logger("auth.external")


# class ExternalAuthService:

#     def __init__(self, tenant_config: TenantConfig):
#         self.tenant_config = tenant_config

#     def verify_token(self, token: str) -> str:
#         """
#         Verify integrator-issued JWT and return external_user_id.
#         """

#         auth_cfg = self.tenant_config.auth.external.jwt

#         try:
#             payload = jwt.decode(
#                 token,
#                 auth_cfg.jwt.jwks_url,   # simplified (JWKS fetch later)
#                 algorithms=["RS256"],
#                 audience=auth_cfg.jwt.audience,
#                 issuer=auth_cfg.jwt.issuer,
#             )
#         except JWTError:
#             logger.warning("Invalid external JWT", tenant_id=self.tenant_config.tenant_id)
#             raise

#         user_id = payload.get("sub")
#         if not user_id:
#             raise ValueError("Missing subject in external token")

#         logger.info(
#             "External token verified",
#             tenant_id=self.tenant_config.tenant_id,
#             external_user_id=user_id,
#         )

#         return user_id
import structlog
import requests
from jose import jwt, JWTError
from jose.exceptions import JWKError
from app.core.config.models import TenantConfig

logger = structlog.get_logger("auth.external")


class ExternalAuthService:

    def __init__(self, tenant_config: TenantConfig):
        self.tenant_config = tenant_config

    def verify_token(self, token: str) -> str:
        """
        Verify integrator-issued JWT and return external_user_id.
        """

        auth_cfg = self.tenant_config.auth.external.jwt
        jwks_url = auth_cfg.jwt.jwks_url  # Ensure this is set correctly

        # Check if jwks_url is None or empty
        if not jwks_url:
            logger.warning("JWKS URL is missing, skipping JWT verification", tenant_id=self.tenant_config.tenant_id)
            return None  # Skip JWT verification

        # Fetch the JWKS keys from the URL
        jwks = self._get_jwks(jwks_url)

        try:
            # Get JWT header to extract 'kid' (Key ID)
            header = jwt.get_unverified_header(token)
            if header is None or 'kid' not in header:
                logger.warning("Missing 'kid' in JWT header", tenant_id=self.tenant_config.tenant_id)
                return None  # Skip JWT if 'kid' is missing

            # Find the matching key in JWKS using 'kid'
            key = self._get_jwk_from_jwks(jwks, header['kid'])
            
            # Decode the JWT using the key
            payload = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=auth_cfg.jwt.audience,
                issuer=auth_cfg.jwt.issuer,
            )

        except (JWTError, JWKError, ValueError) as e:
            logger.warning("Invalid external JWT", tenant_id=self.tenant_config.tenant_id, error=str(e))
            return None  # Skip if JWT is invalid

        user_id = payload.get("sub")
        if not user_id:
            logger.warning("Missing subject in external token", tenant_id=self.tenant_config.tenant_id)
            return None  # Skip if subject is missing in JWT

        logger.info(
            "External token verified",
            tenant_id=self.tenant_config.tenant_id,
            external_user_id=user_id,
        )

        return user_id

    def _get_jwks(self, jwks_url: str):
        """Fetch JWKS from the given URL."""
        try:
            response = requests.get(jwks_url)
            response.raise_for_status()  # Will raise an exception for 4xx/5xx status codes
            jwks = response.json()
            return jwks
        except requests.exceptions.RequestException as e:
            logger.warning("Failed to fetch JWKS", tenant_id=self.tenant_config.tenant_id, error=str(e))
            return None  # Skip if JWKS fetch fails

    def _get_jwk_from_jwks(self, jwks: dict, kid: str):
        """Get the correct JWK from the JWKS list based on the 'kid'."""
        if not jwks:
            logger.warning("No JWKS provided, skipping key matching", tenant_id=self.tenant_config.tenant_id)
            return None  # Skip if JWKS is empty or None

        for jwk_data in jwks.get("keys", []):
            if jwk_data.get("kid") == kid:
                try:
                    key = jwt.algorithms.RSAAlgorithm.from_jwk(jwk_data)
                    return key
                except Exception as e:
                    logger.warning("Error parsing JWK", tenant_id=self.tenant_config.tenant_id, error=str(e))
                    return None  # Skip if JWK parsing fails
        
        logger.warning("Key ID not found in JWKS", tenant_id=self.tenant_config.tenant_id, kid=kid)
        return None  # Skip if the key ID is not found in the JWKS
