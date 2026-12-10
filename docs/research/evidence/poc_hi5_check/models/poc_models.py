from odoo import fields, models


class PocDraftOldStyle(models.Model):
    """Viet theo cach SDS ban cu: _sql_constraints."""
    _name = 'poc.draft.old'
    _description = 'POC draft - _sql_constraints'
    leave_id = fields.Many2one('hr.leave')
    _sql_constraints = [
        ('one_leave_per_draft', 'UNIQUE(leave_id)', 'Moi ban nhap chi tao mot don.'),
    ]


class PocDraftNewStyle(models.Model):
    """Viet theo API cua Odoo 19: models.Constraint."""
    _name = 'poc.draft.new'
    _description = 'POC draft - models.Constraint'
    leave_id = fields.Many2one('hr.leave')
    _one_leave_per_draft = models.Constraint(
        'UNIQUE(leave_id)', 'Moi ban nhap chi tao mot don.')
