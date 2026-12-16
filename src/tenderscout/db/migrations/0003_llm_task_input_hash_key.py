# One llm_task row per input, so a Claude task is never done twice (FR-005, ADR 0012).

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenderscout", "0002_schema")]

    operations = [
        migrations.AddConstraint(
            model_name="llmtask",
            constraint=models.UniqueConstraint(
                fields=("input_hash",), name="llm_task_input_hash_key"
            ),
        ),
    ]
