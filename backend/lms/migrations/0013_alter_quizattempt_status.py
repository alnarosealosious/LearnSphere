
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('lms', '0012_quizanswer'),
    ]

    operations = [
        migrations.AlterField(
            model_name='quizattempt',
            name='status',
            field=models.CharField(
                choices=[
                    ('in_progress', 'In Progress'),
                    ('submitted', 'Submitted'),
                    ('evaluated', 'Evaluated'),
                    ('expired', 'Expired'),
                ],
                default='in_progress',
                max_length=15,
            ),
        ),
    ]
