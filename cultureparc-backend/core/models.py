import uuid
from django.db import models
from django.contrib.auth.models import User


# ════════════════════════════════════════════════════
# PROFIL UTILISATEUR (étend le User Django natif)
# ════════════════════════════════════════════════════
class Profil(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil')
    telephone = models.CharField(max_length=20, blank=True)
    points_fidelite = models.PositiveIntegerField(default=0)
    date_inscription = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name} ({self.points_fidelite} pts)"


# ════════════════════════════════════════════════════
# FILMS & SÉANCES
# ════════════════════════════════════════════════════
class Film(models.Model):
    TARIF_CHOICES = [
        ('standard', 'Standard'),
        ('avant-premiere', 'Avant-première'),
    ]

    titre = models.CharField(max_length=200)
    genre = models.CharField(max_length=150)
    synopsis = models.TextField(blank=True)
    acteurs = models.TextField(blank=True, help_text="Séparés par des virgules")
    duree = models.CharField(max_length=20, blank=True, default="—")
    poster_portrait = models.ImageField(upload_to='films/portrait/', blank=True, null=True)
    poster_paysage = models.ImageField(upload_to='films/paysage/', blank=True, null=True)
    bande_annonce = models.FileField(upload_to='films/trailers/', blank=True, null=True)
    type_tarif = models.CharField(max_length=20, choices=TARIF_CHOICES, default='standard')
    age_minimum = models.PositiveSmallIntegerField(null=True, blank=True)
    actif_cette_semaine = models.BooleanField(default=True)
    nouveau = models.BooleanField(default=False)

    def __str__(self):
        return self.titre


class Seance(models.Model):
    VILLE_CHOICES = [('PN', 'Pointe-Noire'), ('BZ', 'Brazzaville')]
    LANGUE_CHOICES = [('VF', 'Version Française'), ('VO', 'Version Originale'), ('VOSTFR', 'VO sous-titrée FR')]

    film = models.ForeignKey(Film, on_delete=models.CASCADE, related_name='seances')
    jour = models.DateField()
    heure = models.TimeField()
    ville = models.CharField(max_length=2, choices=VILLE_CHOICES)
    langue = models.CharField(max_length=6, choices=LANGUE_CHOICES, default='VF')
    places_totales = models.PositiveIntegerField(default=100)
    places_vendues = models.PositiveIntegerField(default=0)
    nouveau = models.BooleanField(default=False)

    @property
    def places_disponibles(self):
        return self.places_totales - self.places_vendues

    def __str__(self):
        return f"{self.film.titre} — {self.jour} {self.heure} ({self.ville})"

class TarifFilm(models.Model):
    APPLICABLE_CHOICES = [
        ('standard', 'Films standard'),
        ('avant-premiere', 'Films en avant-première'),
    ]

    label = models.CharField(max_length=50, help_text="Ex: Standard, Étudiant, Enfant, Avant-première")
    prix = models.PositiveIntegerField(help_text="En FCFA")
    applicable_a = models.CharField(max_length=20, choices=APPLICABLE_CHOICES, default='standard')
    necessite_verification = models.BooleanField(default=False, help_text="Étudiant/Enfant — vérification au guichet")

    def __str__(self):
        return f"{self.label} — {self.prix} FCFA ({self.get_applicable_a_display()})"

    class Meta:
        ordering = ['applicable_a', 'prix']

# ════════════════════════════════════════════════════
# ÉVÉNEMENTS & TARIFS
# ════════════════════════════════════════════════════
class Evenement(models.Model):
    VILLE_CHOICES = [('PN', 'Pointe-Noire'), ('BZ', 'Brazzaville'), ('both', 'Les deux villes')]

    titre = models.CharField(max_length=200)
    type_evenement = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    poster = models.ImageField(upload_to='events/', blank=True, null=True)
    ville = models.CharField(max_length=4, choices=VILLE_CHOICES)
    date_event = models.DateField()
    heure_event = models.TimeField()
    entree_libre = models.BooleanField(default=False)

    def __str__(self):
        return self.titre


class TarifEvent(models.Model):
    evenement = models.ForeignKey(Evenement, on_delete=models.CASCADE, related_name='tarifs')
    label = models.CharField(max_length=100)
    prix = models.PositiveIntegerField(help_text="En FCFA")
    places_totales = models.PositiveIntegerField(default=100)
    places_vendues = models.PositiveIntegerField(default=0)

    @property
    def places_disponibles(self):
        return self.places_totales - self.places_vendues

    def __str__(self):
        return f"{self.evenement.titre} — {self.label} ({self.prix} FCFA)"


# ════════════════════════════════════════════════════
# COMMANDES
# ════════════════════════════════════════════════════
class Commande(models.Model):
    TYPE_OBJET_CHOICES = [('film', 'Film'), ('evenement', 'Événement')]
    STATUT_CHOICES = [
        ('en_attente_paiement', 'En attente de paiement'),
        ('en_attente_solde', 'En attente de solde (réservation 50%)'),
        ('paye', 'Payé intégralement'),
        ('annule', 'Annulé'),
    ]
    MOYEN_PAIEMENT_CHOICES = [('airtel', 'Airtel Money'), ('mobile', 'MTN Mobile Money')]
    VILLE_CHOICES = [('PN', 'Pointe-Noire'), ('BZ', 'Brazzaville')]

    profil = models.ForeignKey(Profil, on_delete=models.CASCADE, related_name='commandes')
    type_objet = models.CharField(max_length=10, choices=TYPE_OBJET_CHOICES)

    # Référence polymorphe simple : on pointe soit vers une Seance, soit vers un TarifEvent
    seance = models.ForeignKey(Seance, on_delete=models.SET_NULL, null=True, blank=True, related_name='commandes')
    tarif_event = models.ForeignKey(TarifEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name='commandes')
    tarif_film = models.ForeignKey(TarifFilm, on_delete=models.SET_NULL, null=True, blank=True, related_name='commandes')

    ville = models.CharField(max_length=2, choices=VILLE_CHOICES)
    quantite_places = models.PositiveIntegerField(default=1)
    montant_total = models.PositiveIntegerField(help_text="En FCFA")
    montant_paye = models.PositiveIntegerField(default=0, help_text="En FCFA")
    statut = models.CharField(max_length=25, choices=STATUT_CHOICES, default='en_attente_paiement')
    moyen_paiement = models.CharField(max_length=10, choices=MOYEN_PAIEMENT_CHOICES, blank=True)
    telephone_paiement = models.CharField(max_length=20, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    @property
    def reste_a_payer(self):
        return self.montant_total - self.montant_paye

    def __str__(self):
        objet = self.seance.film.titre if self.seance else (self.tarif_event.evenement.titre if self.tarif_event else "—")
        return f"Commande #{self.id} — {objet} ({self.statut})"


# ════════════════════════════════════════════════════
# TICKETS (jetons QR) — une commande peut générer
# plusieurs tickets successifs : SOLDE puis ENTREE
# ════════════════════════════════════════════════════
class Ticket(models.Model):
    TYPE_JETON_CHOICES = [
        ('solde', 'Ticket de solde (non scannable en salle)'),
        ('entree', "Billet d'entrée (QR scannable)"),
    ]
    STATUT_CHOICES = [
        ('valide', 'Valide'),
        ('consomme', 'Consommé'),
        ('expire', 'Expiré (remplacé par un nouveau jeton)'),
    ]

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='tickets')
    jeton_uuid = models.CharField(max_length=64, unique=True, default=uuid.uuid4, editable=False)
    type_jeton = models.CharField(max_length=10, choices=TYPE_JETON_CHOICES)
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='valide')
    date_generation = models.DateTimeField(auto_now_add=True)
    date_consommation = models.DateTimeField(null=True, blank=True)
    scanne_par = models.CharField(max_length=100, blank=True, help_text="Identifiant du membre du staff")

    def __str__(self):
        return f"{self.jeton_uuid} ({self.type_jeton} — {self.statut})"


# ════════════════════════════════════════════════════
# HISTORIQUE DES SCANS (trace chaque tentative, même les fraudes)
# ════════════════════════════════════════════════════
class HistoriqueScan(models.Model):
    RESULTAT_CHOICES = [
        ('valide', 'Valide — accès autorisé'),
        ('inconnu', 'Code inconnu'),
        ('fraude', 'Fraude — déjà consommé'),
    ]

    ticket = models.ForeignKey(Ticket, on_delete=models.SET_NULL, null=True, blank=True, related_name='historique_scans')
    code_scanne = models.CharField(max_length=64, help_text="Conservé même si le ticket n'existe pas")
    resultat = models.CharField(max_length=10, choices=RESULTAT_CHOICES)
    horodatage = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.horodatage:%d/%m %H:%M} — {self.code_scanne} ({self.resultat})"


# ════════════════════════════════════════════════════
# POINTS DE FIDÉLITÉ — déclenchés uniquement
# au scan d'entrée (présence confirmée), pas au paiement
# ════════════════════════════════════════════════════
class PointsLog(models.Model):
    profil = models.ForeignKey(Profil, on_delete=models.CASCADE, related_name='points_logs')
    commande = models.ForeignKey(Commande, on_delete=models.SET_NULL, null=True, blank=True, related_name='points_logs')
    points_attribues = models.PositiveIntegerField()
    date_attribution = models.DateTimeField(auto_now_add=True)
    raison = models.CharField(max_length=255, help_text="Ex: entrée confirmée, bonus multiplace")

class ProgrammeAffiche(models.Model):
    VILLE_CHOICES = [('PN', 'Pointe-Noire'), ('BZ', 'Brazzaville'), ('both', 'Les deux villes')]
    image = models.ImageField(upload_to='programme/')
    ville = models.CharField(max_length=4, choices=VILLE_CHOICES, default='both')
    date_upload = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Affiche programme — {self.date_upload:%d/%m/%Y}"

    def __str__(self):
        return f"+{self.points_attribues} pts — {self.profil.user.username} ({self.raison})"
    
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender=User)
def creer_profil_automatiquement(sender, instance, created, **kwargs):
    if created:
        Profil.objects.get_or_create(user=instance)

class SessionAdminActive(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='session_admin_active')
    session_key = models.CharField(max_length=40)
    date_connexion = models.DateTimeField(auto_now=True)