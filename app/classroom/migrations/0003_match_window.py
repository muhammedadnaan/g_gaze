from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('classroom', '0002_identitycheck_attendance_method_and_more')]
    operations = [
        migrations.AddField('identitycheck', name, models.DateTimeField(null=True))
        for name in ('match_start', 'sample_at')
    ]
