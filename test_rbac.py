from rbac import has_permission, get_role_permissions

print("UPLOADER:", get_role_permissions("UPLOADER"))
print("DATA_ANALYST:", get_role_permissions("DATA_ANALYST"))
print("DATA_ENGINEER:", get_role_permissions("DATA_ENGINEER"))
print("ADMIN:", get_role_permissions("ADMIN"))

print("\nPermission tests:")

print(has_permission("UPLOADER", "upload_csv"))
print(has_permission("UPLOADER", "read_gold"))
print(has_permission("DATA_ANALYST", "read_gold"))
print(has_permission("DATA_ENGINEER", "trigger_ingestion"))
print(has_permission("ADMIN", "manage_roles"))