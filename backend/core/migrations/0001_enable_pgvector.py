from django.db import migrations
from pgvector.django import VectorExtension


class Migration(migrations.Migration):
    """Enable the pgvector extension (CREATE EXTENSION IF NOT EXISTS vector).

    Models with embedding columns (stage 3) depend on this migration.
    """

    initial = True
    dependencies = []
    operations = [VectorExtension()]
