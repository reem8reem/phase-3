{
    'name': 'Bromelia',
    'version': '1.0',
    'summary': 'Property and Rental Management System',
    'description': 'Bromelia property and rental management module with customer booking portal.',
    'depends': ['base', 'website'],
    'application': True,
    'data': [
        'security/ir.model.access.csv',
        'views/estate_guest_count_data.xml',
        'views/estate_property_data.xml',
        'views/estate_property_views.xml',
        'views/estate_property_type_views.xml',
        'views/estate_property_tag_views.xml',
        'views/estate_booking_views.xml',
        'views/estate_menus.xml',
        'views/website_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'bromelia/static/src/css/bromelia.css',
            'bromelia/static/src/js/booking.js',
        ],
    },
}
