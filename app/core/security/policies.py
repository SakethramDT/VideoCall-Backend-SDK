import structlog

logger = structlog.get_logger("auth.policy")


# def enforce_permission(
#     permissions: list[str],
#     required: str,
# ) -> None:
#     if required not in permissions:
#         logger.warning(
#             "Permission denied",
#             required_permission=required,
#         )
#         raise PermissionError("Permission denied")

def enforce_permission(
    permissions: list[str],
    required: str,
) -> None:
    # Log the permissions being checked
    logger.info(f"Checking if required permission '{required}' exists in the user's permissions.")
    
    # Check if the required permission is in the list of permissions
    if required not in permissions:
        logger.warning(
            "Permission denied",
            required_permission=required,
            available_permissions=permissions,  # Log available permissions
        )
        # Optionally, log which permission is missing
        logger.info(f"User does not have the required permission: '{required}'")
        
        # Raise an exception with a more detailed message
        raise PermissionError(f"Permission denied: '{required}' not found in user's permissions.")
    
    # Log success if the permission is found
    logger.info(f"User has the required permission: '{required}'")
