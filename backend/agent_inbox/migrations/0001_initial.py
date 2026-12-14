from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name='AgentMessage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('external_id', models.CharField(max_length=255, unique=True)),
                ('agent', models.CharField(max_length=24)),
                ('agent_label', models.CharField(max_length=100)),
                ('sender', models.CharField(blank=True, max_length=255)),
                ('subject', models.CharField(max_length=255)),
                ('category', models.CharField(default='autre', max_length=30)),
                ('category_label', models.CharField(default='Autre', max_length=80)),
                ('status', models.CharField(db_index=True, default='nouveau', max_length=35)),
                ('body', models.TextField(blank=True)),
                ('analysis', models.TextField(blank=True)),
                ('proposed_action', models.TextField(blank=True)),
                ('action_code', models.CharField(blank=True, max_length=60)),
                ('context', models.JSONField(default=dict)),
                ('events', models.JSONField(default=list)),
                ('decision', models.CharField(blank=True, max_length=30)),
                ('admin_instruction', models.TextField(blank=True)),
                ('selected_identity_id', models.IntegerField(blank=True, null=True)),
                ('previous_status', models.CharField(blank=True, max_length=35)),
                ('result_summary', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('decided_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={'ordering': ['-created_at', '-id'], 'db_table': 'messages_agent'},
        ),
    ]
