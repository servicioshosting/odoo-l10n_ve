# Clear a 17 leftover root-menu action. Odoo XML omits `action` on update when
# the menuitem tag has none, so a deleted window action can remain on the
# Auditoria app. Odoo 18 `load_web_menus` then raises MissingError (HTTP 400).


def migrate(cr, version):
    cr.execute(
        """
        UPDATE ir_ui_menu m
           SET action = NULL
          FROM ir_model_data d
         WHERE d.model = 'ir.ui.menu'
           AND d.module = 'l10n_ve_auditlog'
           AND d.name = 'l10n_ve_auditlog_menu'
           AND d.res_id = m.id
           AND COALESCE(m.action, '') <> ''
        """
    )
