# The manifest file tells Odoo the module's name, dependencies,
# and which files should be loaded when the module is installed.

{
    'name': 'Bromelia',
    'version': '1.0',
    'summary': 'Property and Rental Management System',
    'description': 'Bromelia property and rental management module.',
    'depends': [
    'base',
    'website',
    'payment',
    ],
    'application': True,
    'data': [
        "views/estate_property_views.xml",
        "views/estate_property_type_views.xml",
        "views/estate_property_tag_views.xml",
        "views/estate_menus.xml",
        "security/ir.model.access.csv",
        "views/membership_application_views.xml",
        "views/membership_application_menus.xml",
        "views/membership_website_templates.xml",
    ]
}