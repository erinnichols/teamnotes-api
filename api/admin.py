from django.contrib import admin

from .models import Membership, Note, Team, Token

admin.site.register(Team)
admin.site.register(Membership)
admin.site.register(Note)
admin.site.register(Token)
