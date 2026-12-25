# Quality Control Lite (Odoo 19)

A small Odoo module for industrial quality control.

- Control plans with characteristics and tolerances per product
- Inspections that copy the limits and give pass/fail results
- Automatic non-conformity when a measurement fails, with root cause and corrective action
- Cp/Cpk per control point (overall sample standard deviation, validated inspections only)
- Inspector and Manager access groups, automated tests
- PDF inspection report (Print menu; requires wkhtmltopdf)

## Install
Add this repository folder to `addons_path`, update the apps list and install **Quality Control Lite**.

## Test
    odoo-bin -d test_db --addons-path=odoo/addons,addons,<this_repo> -i quality_control_lite --test-enable --test-tags /quality_control_lite --stop-after-init

Developed with AI assistance (Claude).

License: LGPL-3
