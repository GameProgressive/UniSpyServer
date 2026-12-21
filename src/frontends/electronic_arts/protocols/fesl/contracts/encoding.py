from datetime import UTC, datetime

Fields = dict[str, object]


def render(txn: str, values: Fields) -> Fields:
    fields = values.copy()
    if "errorCode" in fields:
        fields["errorContainer.[]"] = 0
    if "countryDesc" in fields:
        fields["countryDesc"] = f'"{fields["countryDesc"]}"'
    if "server_time" in fields:
        fields["curTime"] = datetime.fromtimestamp(
            fields.pop("server_time"), UTC
        ).strftime("%b-%d-%Y %H:%M:%S UTC")
    if "names" in fields:
        key = "personas" if txn == "NuGetPersonas" else "subAccounts"
        names = fields.pop("names")
        fields[key + ".[]"] = len(names)
        fields.update({f"{key}.{i}": f'"{name}"' for i, name in enumerate(names)})
    if "features" in fields:
        features = fields.pop("features")
        fields["entitledGameFeatureWrappers.[]"] = len(features)
        for i, feature in enumerate(features):
            prefix = f"entitledGameFeatureWrappers.{i}."
            fields.update(
                {
                    prefix + "gameFeatureId": feature["game_feature_id"],
                    prefix + "status": feature["status"],
                    prefix
                    + "entitlementExpirationDays": feature[
                        "entitlement_expiration_days"
                    ],
                    prefix
                    + "entitlementExpirationDate": feature[
                        "entitlement_expiration_date"
                    ],
                    prefix + "message": feature["message"],
                }
            )
    if "sites" in fields:
        sites = fields.pop("sites")
        fields["pingSites.[]"] = len(sites)
        for i, site in enumerate(sites):
            for attr in ("addr", "name", "type"):
                fields[f"pingSites.{i}.{attr}"] = site[attr]
    if "matches" not in fields:
        return fields
    matches = fields["matches"]
    if txn == "NuGetEntitlementCount":
        return {"entitlementCount": len(matches), "count": len(matches)}
    uid = fields["uid"]
    filters = {
        "entitlementTag": "entitlement_tag",
        "groupName": "group_name",
        "productCatalog": "product_catalog",
        "productId": "product_id",
        "status": "status",
    }
    fields = {"entitlements.[]": len(matches)}
    for i, row in enumerate(matches):
        prefix = f"entitlements.{i}."
        fields[prefix + "entitlementId"] = row["entitlement_id"]
        fields.update({prefix + key: row[col] for key, col in filters.items()})
        fields.update(
            {
                prefix + "masterUserId": uid,
                prefix + "expires": int(row["expires"]),
                prefix + "grantStartDate": row["grant_start_date"],
                prefix + "grantEndDate": row["grant_end_date"],
                prefix + "attributes.[]": len(row["attributes"]),
            }
        )
        for j, attribute in enumerate(row["attributes"]):
            for key in ("name", "value"):
                fields[f"{prefix}attributes.{j}.{key}"] = attribute[key]
    return fields
