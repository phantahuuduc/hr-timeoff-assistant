from odoo import http


class PocController(http.Controller):
    @http.route('/poc_hi5/old_json', type='json', auth='user')
    def old_json(self):
        return {'ok': True}

    @http.route('/poc_hi5/new_jsonrpc', type='jsonrpc', auth='user')
    def new_jsonrpc(self):
        return {'ok': True}
