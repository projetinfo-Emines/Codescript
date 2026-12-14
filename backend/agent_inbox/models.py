from django.db import models


class AgentMessage(models.Model):
    """Messages inter-agents, sans modifier les neuf tables métier existantes."""

    external_id = models.CharField(max_length=255, unique=True)
    agent = models.CharField(max_length=24)
    agent_label = models.CharField(max_length=100)
    sender = models.CharField(max_length=255, blank=True)
    subject = models.CharField(max_length=255)
    category = models.CharField(max_length=30, default='autre')
    category_label = models.CharField(max_length=80, default='Autre')
    status = models.CharField(max_length=35, default='nouveau', db_index=True)
    body = models.TextField(blank=True)
    analysis = models.TextField(blank=True)
    proposed_action = models.TextField(blank=True)
    action_code = models.CharField(max_length=60, blank=True)
    context = models.JSONField(default=dict)
    events = models.JSONField(default=list)
    decision = models.CharField(max_length=30, blank=True)
    admin_instruction = models.TextField(blank=True)
    selected_identity_id = models.IntegerField(null=True, blank=True)
    previous_status = models.CharField(max_length=35, blank=True)
    result_summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']
        db_table = 'messages_agent'

    def __str__(self):
        return f'{self.agent}: {self.subject}'
