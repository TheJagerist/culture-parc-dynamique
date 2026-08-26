from django.contrib import admin
from .models import (
    Profil, Film, Seance, Evenement, TarifEvent, TarifFilm,
    Commande, Ticket, HistoriqueScan, PointsLog,
)
from .models import ProgrammeAffiche

@admin.register(ProgrammeAffiche)
class ProgrammeAfficheAdmin(admin.ModelAdmin):
    list_display = ('id', 'date_upload')


class SeanceInline(admin.TabularInline):
    model = Seance
    extra = 1


@admin.register(Film)
class FilmAdmin(admin.ModelAdmin):
    list_display = ('titre', 'genre', 'type_tarif', 'actif_cette_semaine')
    list_filter = ('type_tarif', 'actif_cette_semaine')
    search_fields = ('titre',)
    inlines = [SeanceInline]


class TarifEventInline(admin.TabularInline):
    model = TarifEvent
    extra = 1


@admin.register(Evenement)
class EvenementAdmin(admin.ModelAdmin):
    list_display = ('titre', 'type_evenement', 'ville', 'date_event', 'entree_libre')
    list_filter = ('ville', 'entree_libre')
    search_fields = ('titre',)
    inlines = [TarifEventInline]

@admin.register(TarifFilm)
class TarifFilmAdmin(admin.ModelAdmin):
    list_display = ('label', 'prix', 'applicable_a', 'necessite_verification')
    list_filter = ('applicable_a', 'necessite_verification')


@admin.register(Profil)
class ProfilAdmin(admin.ModelAdmin):
    list_display = ('user', 'telephone', 'points_fidelite', 'date_inscription')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    readonly_fields = ('jeton_uuid', 'date_generation', 'date_consommation')


@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ('id', 'profil', 'type_objet', 'ville', 'quantite_places', 'montant_total', 'montant_paye', 'statut', 'date_creation')
    list_filter = ('type_objet', 'statut', 'ville')
    inlines = [TicketInline]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('jeton_uuid', 'commande', 'type_jeton', 'statut', 'date_generation', 'date_consommation')
    list_filter = ('type_jeton', 'statut')
    readonly_fields = ('jeton_uuid',)


@admin.register(HistoriqueScan)
class HistoriqueScanAdmin(admin.ModelAdmin):
    list_display = ('horodatage', 'code_scanne', 'resultat', 'ticket')
    list_filter = ('resultat',)
    readonly_fields = ('horodatage',)


@admin.register(PointsLog)
class PointsLogAdmin(admin.ModelAdmin):
    list_display = ('profil', 'points_attribues', 'raison', 'date_attribution', 'commande')
    readonly_fields = ('date_attribution',)