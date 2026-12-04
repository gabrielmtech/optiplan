
from django.db import migrations


def create_missing_tables(apps, schema_editor):
    connection = schema_editor.connection
    existing_tables = set(connection.introspection.table_names())

    models_to_create = [
        "PlanningScenario",
        "OEERecord",
    ]

    for model_name in models_to_create:
        model = apps.get_model("planning", model_name)
        table_name = model._meta.db_table

        if table_name not in existing_tables:
            schema_editor.create_model(model)
            existing_tables.add(table_name)


class Migration(migrations.Migration):

    dependencies = [
        ("planning", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_missing_tables,
            migrations.RunPython.noop,
        ),
    ]
