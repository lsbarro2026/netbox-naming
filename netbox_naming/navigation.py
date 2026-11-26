from netbox.plugins import PluginMenu, PluginMenuButton, PluginMenuItem

conventions_item = PluginMenuItem(
    link="plugins:netbox_naming:namingconvention_list",
    link_text="Naming Conventions",
    permissions=["netbox_naming.view_namingconvention"],
    buttons=(
        PluginMenuButton(
            link="plugins:netbox_naming:namingconvention_add",
            title="Add",
            icon_class="mdi mdi-plus-thick",
            permissions=["netbox_naming.add_namingconvention"],
        ),
    ),
)

replacements_item = PluginMenuItem(
    link="plugins:netbox_naming:namereplacement_list",
    link_text="Name Replacements",
    permissions=["netbox_naming.view_namereplacement"],
    buttons=(
        PluginMenuButton(
            link="plugins:netbox_naming:namereplacement_add",
            title="Add",
            icon_class="mdi mdi-plus-thick",
            permissions=["netbox_naming.add_namereplacement"],
        ),
    ),
)

generate_item = PluginMenuItem(
    link="plugins:netbox_naming:generate",
    link_text="Generate names",
    permissions=["netbox_naming.view_namingconvention", "dcim.view_device"],
)

inventory_item = PluginMenuItem(
    link="plugins:netbox_naming:inventory",
    link_text="Inventory",
    permissions=["netbox_naming.view_namingconvention", "dcim.view_device"],
)

backup_item = PluginMenuItem(
    link="plugins:netbox_naming:backup",
    link_text="Backup / restore",
    permissions=["netbox_naming.view_namingconvention", "netbox_naming.view_namereplacement"],
)

menu = PluginMenu(
    label="Naming",
    groups=(
        ("Conventions", (conventions_item, replacements_item)),
        ("Generator", (generate_item, inventory_item)),
        ("Data", (backup_item,)),
    ),
    icon_class="mdi mdi-label-outline",
)
