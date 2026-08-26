from rest_framework.permissions import IsAdminUser
from .models import Seance, TarifFilm
from .serializers import TicketSerializer
from django.db import transaction
from rest_framework import generics, status
from django.contrib.auth import authenticate, login, logout
from rest_framework.views import APIView
from .serializers import InscriptionSerializer
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.utils import timezone
from .models import Ticket, HistoriqueScan,PointsLog
from datetime import timedelta
from django.db.models import Sum, F

from .models import Film, Evenement, Commande, Profil, TarifEvent
from .serializers import FilmSerializer, FilmCreateSerializer, SeanceCreateSerializer, EvenementCreateSerializer, TarifEventCreateSerializer, EvenementSerializer, CommandeSerializer, ProfilSerializer, CommandeDetailSerializer



# ── Films & Programme ────────────────────────────────
class FilmListView(generics.ListAPIView):
    serializer_class = FilmSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Film.objects.filter(
            actif_cette_semaine=True,
            seances__isnull=False,
        ).distinct().prefetch_related('seances')


class FilmDetailView(generics.RetrieveAPIView):
    queryset = Film.objects.all()
    serializer_class = FilmSerializer
    permission_classes = [AllowAny]


# ── Événements ────────────────────────────────────────
class EvenementListView(generics.ListAPIView):
    serializer_class = EvenementSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        aujourdhui = timezone.now().date()
        return Evenement.objects.filter(
            date_event__gte=aujourdhui - timedelta(days=1)
        ).prefetch_related('tarifs')

# ── Gestion films (admin) ─────────────────────────────
from rest_framework.parsers import MultiPartParser, FormParser

class FilmCreateView(generics.CreateAPIView):
    queryset = Film.objects.all()
    serializer_class = FilmCreateSerializer
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser]


class FilmUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Film.objects.all()
    serializer_class = FilmCreateSerializer
    permission_classes = [IsAdminUser]


class SeanceCreateView(generics.CreateAPIView):
    queryset = Seance.objects.all()
    serializer_class = SeanceCreateSerializer
    permission_classes = [IsAdminUser]

class SeanceUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Seance.objects.all()
    serializer_class = SeanceCreateSerializer
    permission_classes = [IsAdminUser]


# ── Gestion événements (admin) ────────────────────────
class EvenementCreateView(generics.CreateAPIView):
    queryset = Evenement.objects.all()
    serializer_class = EvenementCreateSerializer
    permission_classes = [IsAdminUser]


class EvenementUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Evenement.objects.all()
    serializer_class = EvenementCreateSerializer
    permission_classes = [IsAdminUser]


class TarifEventCreateView(generics.CreateAPIView):
    queryset = TarifEvent.objects.all()
    serializer_class = TarifEventCreateSerializer
    permission_classes = [IsAdminUser]

class TarifEventUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = TarifEvent.objects.all()
    serializer_class = TarifEventCreateSerializer
    permission_classes = [IsAdminUser]


# ── Liste des tarifs films (pour les menus déroulants admin) ──
class TarifFilmListView(generics.ListAPIView):
    queryset = TarifFilm.objects.all()
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        from rest_framework import serializers as drf_serializers

        class _S(drf_serializers.ModelSerializer):
            class Meta:
                model = TarifFilm
                fields = ['id', 'label', 'prix', 'applicable_a', 'necessite_verification']
        return _S

# ── Profil (compte.html) ─────────────────────────────
class MonProfilView(generics.RetrieveAPIView):
    serializer_class = ProfilSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user.profil


# ── Commandes ─────────────────────────────────────────
class CommandeCreateView(generics.CreateAPIView):
    serializer_class = CommandeSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(profil=self.request.user.profil)


class MesCommandesView(generics.ListAPIView):
    serializer_class = CommandeDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Commande.objects.filter(
            profil=self.request.user.profil
        ).select_related(
            'seance__film', 'tarif_event__evenement', 'tarif_film'
        ).prefetch_related('tickets', 'points_logs').order_by('-date_creation')
    
# ── Authentification client ──────────────────────────
class InscriptionView(generics.CreateAPIView):
    serializer_class = InscriptionSerializer
    permission_classes = [AllowAny]



@api_view(['POST'])
def connexion_view(request):
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response({'erreur': 'Identifiants invalides.'}, status=status.HTTP_401_UNAUTHORIZED)
    if user.is_staff:
        return Response({'erreur': 'Ce compte est un compte administrateur.'}, status=status.HTTP_403_FORBIDDEN)
    login(request, user)
    return Response(ProfilSerializer(user.profil).data)


@api_view(['POST'])
def deconnexion_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        SessionAdminActive.objects.filter(user=request.user).delete()
    logout(request)
    return Response({'message': 'Déconnecté.'})


# ── Authentification admin (staff uniquement) ────────
from django.contrib.sessions.models import Session
from .models import SessionAdminActive

@api_view(['POST'])
def admin_connexion_view(request):
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_staff:
        return Response({'erreur': 'Identifiants administrateur invalides.'}, status=status.HTTP_401_UNAUTHORIZED)

    # Vérifie si une session admin est déjà active pour ce compte
    session_existante = SessionAdminActive.objects.filter(user=user).first()
    if session_existante:
        session_valide = Session.objects.filter(
            session_key=session_existante.session_key,
            expire_date__gt=timezone.now()
        ).exists()
        if session_valide:
            return Response(
                {'erreur': 'Une session est déjà en cours avec ce compte administrateur.'},
                status=status.HTTP_409_CONFLICT
            )

    login(request, user)
    request.session.set_expiry(216000)  # 24h pour les sessions admin uniquement
    SessionAdminActive.objects.update_or_create(
        user=user, defaults={'session_key': request.session.session_key}
    )
    return Response({'message': f'Bienvenue {user.username}', 'is_staff': True})

# ── Confirmation de paiement (simulée) ───────────────
@api_view(['POST'])
def confirmer_paiement_view(request, commande_id):
    try:
        commande = Commande.objects.select_related('seance', 'tarif_event').get(
            id=commande_id, profil=request.user.profil
        )
    except Commande.DoesNotExist:
        return Response({'erreur': 'Commande introuvable.'}, status=status.HTTP_404_NOT_FOUND)

    if commande.statut not in ('en_attente_paiement',):
        return Response({'erreur': 'Cette commande a déjà été traitée.'}, status=status.HTTP_400_BAD_REQUEST)

    montant_recu = request.data.get('montant_recu', commande.montant_total)

    if montant_recu > commande.montant_total:
        return Response({
            'erreur': f"Le montant reçu ({montant_recu} FCFA) dépasse le montant total de la commande ({commande.montant_total} FCFA)."
        }, status=status.HTTP_400_BAD_REQUEST)

    if montant_recu < 0:
        return Response({'erreur': 'Le montant reçu ne peut pas être négatif.'}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        commande.montant_paye = montant_recu


        if montant_recu >= commande.montant_total:
            commande.statut = 'paye'
            type_jeton = 'entree'
            _decrementer_places(commande)
        else:
            commande.statut = 'en_attente_solde'
            type_jeton = 'solde'
            _decrementer_places(commande)

        commande.save()

        ticket = Ticket.objects.create(commande=commande, type_jeton=type_jeton)

    return Response({
        'commande': CommandeSerializer(commande).data,
        'ticket': TicketSerializer(ticket).data,
    }, status=status.HTTP_201_CREATED)


def _decrementer_places(commande):
    """Décrémente les places disponibles — uniquement quand le paiement (total ou acompte) est confirmé."""
    if commande.seance:
        commande.seance.places_vendues += commande.quantite_places
        commande.seance.save()
    elif commande.tarif_event:
        commande.tarif_event.places_vendues += commande.quantite_places
        commande.tarif_event.save()

def _calculer_points(commande):
    """Barème simple actuel — sera remplacé par le système de paliers/défis plus tard."""
    if commande.type_objet == 'evenement':
        return 10

    # Film
    est_avant_premiere = commande.seance and commande.seance.film.type_tarif == 'avant-premiere'
    points = commande.quantite_places * (5 if est_avant_premiere else 1)
    if commande.quantite_places >= 2:
        points += 2  # bonus multiplace
    return points

# ── Identification en lecture seule (avant encaissement) ────
@api_view(['POST'])
def identifier_ticket_view(request):
    jeton = request.data.get('jeton_uuid', '').strip()
    if not jeton:
        return Response({'erreur': 'Jeton manquant.'}, status=status.HTTP_400_BAD_REQUEST)

    ticket = Ticket.objects.filter(jeton_uuid=jeton).select_related(
        'commande__seance__film', 'commande__tarif_event__evenement'
    ).first()

    if not ticket:
        HistoriqueScan.objects.create(code_scanne=jeton, resultat='inconnu', note='Identification')
        return Response({'resultat': 'inconnu', 'message': 'Code inconnu.'}, status=status.HTTP_404_NOT_FOUND)

    if ticket.statut != 'valide':
        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='fraude', note=f"Déjà {ticket.get_statut_display().lower()}")
        return Response(
            {'resultat': 'fraude', 'message': f"Déjà {ticket.get_statut_display().lower()}."},
            status=status.HTTP_409_CONFLICT
        )

    commande = ticket.commande
    if commande.seance:
        titre = commande.seance.film.titre
    elif commande.tarif_event:
        titre = commande.tarif_event.evenement.titre
    else:
        titre = '—'

    return Response({
        'resultat': 'valide',
        'type_jeton': ticket.type_jeton,
        'titre': titre,
        'ville': commande.get_ville_display(),
        'quantite_places': commande.quantite_places,
        'montant_total': commande.montant_total,
        'montant_paye': commande.montant_paye,
        'reste_a_payer': commande.reste_a_payer,
    }, status=status.HTTP_200_OK)


# ── Encaissement du solde au guichet (1er scan) ──────
@api_view(['POST'])
def encaisser_solde_view(request):
    jeton = request.data.get('jeton_uuid', '').strip()
    scanne_par = request.data.get('scanne_par', 'inconnu')

    if not jeton:
        return Response({'erreur': 'Jeton manquant.'}, status=status.HTTP_400_BAD_REQUEST)

    ticket = Ticket.objects.filter(jeton_uuid=jeton).select_related('commande').first()

    # Code inconnu
    if not ticket:
        HistoriqueScan.objects.create(code_scanne=jeton, resultat='inconnu')
        return Response({'resultat': 'inconnu', 'message': 'Code inconnu.'}, status=status.HTTP_404_NOT_FOUND)

    # Mauvais type de jeton (ex: on essaie d'encaisser un billet d'entrée comme un solde)
    if ticket.type_jeton != 'solde':
        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='inconnu', note="Type de jeton incorrect pour cette opération")
        return Response({'resultat': 'inconnu', 'message': "Ce code n'est pas un ticket de solde."}, status=status.HTTP_400_BAD_REQUEST)

    # Fraude : déjà consommé
    if ticket.statut != 'valide':
        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='fraude', note=f"Déjà {ticket.statut}")
        return Response({'resultat': 'fraude', 'message': 'Ce ticket a déjà été utilisé.'}, status=status.HTTP_409_CONFLICT)

    commande = ticket.commande

    with transaction.atomic():
        # Expire l'ancien ticket de solde
        ticket.statut = 'consomme'
        ticket.date_consommation = timezone.now()
        ticket.scanne_par = scanne_par
        ticket.save()

        # Encaisse le solde restant
        commande.montant_paye = commande.montant_total
        commande.statut = 'paye'
        commande.save()

        # Génère le nouveau billet d'entrée
        nouveau_ticket = Ticket.objects.create(commande=commande, type_jeton='entree')

        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='valide', note='Solde encaissé, billet d\'entrée émis')

    return Response({
        'resultat': 'valide',
        'message': 'Solde encaissé. Billet d\'entrée généré.',
        'nouveau_ticket': TicketSerializer(nouveau_ticket).data,
    }, status=status.HTTP_200_OK)

# ── Scan d'entrée en salle (2e scan) ─────────────────
@api_view(['POST'])
def scanner_entree_view(request):
    jeton = request.data.get('jeton_uuid', '').strip()
    scanne_par = request.data.get('scanne_par', 'inconnu')

    if not jeton:
        return Response({'erreur': 'Jeton manquant.'}, status=status.HTTP_400_BAD_REQUEST)

    ticket = Ticket.objects.filter(jeton_uuid=jeton).select_related(
        'commande', 'commande__profil', 'commande__seance__film'
    ).first()

    if not ticket:
        HistoriqueScan.objects.create(code_scanne=jeton, resultat='inconnu')
        return Response({'resultat': 'inconnu', 'message': 'Code inconnu.'}, status=status.HTTP_404_NOT_FOUND)

    if ticket.type_jeton != 'entree':
        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='inconnu', note="Ce n'est pas un billet d'entrée.")
        return Response({'resultat': 'inconnu', 'message': "Ce code n'est pas un billet d'entrée valide pour ce contrôle."}, status=status.HTTP_400_BAD_REQUEST)

    if ticket.statut != 'valide':
        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='fraude', note=f"Déjà {ticket.statut}")
        return Response({'resultat': 'fraude', 'message': 'Ce billet a déjà été scanné à l\'entrée.'}, status=status.HTTP_409_CONFLICT)

    commande = ticket.commande

    profil = commande.profil


    with transaction.atomic():
        ticket.statut = 'consomme'
        ticket.date_consommation = timezone.now()
        ticket.scanne_par = scanne_par
        ticket.save()

        points = _calculer_points(commande)
        profil.points_fidelite += points
        profil.save()

        PointsLog.objects.create(
            profil=profil,
            commande=commande,
            points_attribues=points,
            raison="Entrée confirmée à la séance" if commande.type_objet == 'film' else "Entrée confirmée à l'événement",
        )

        HistoriqueScan.objects.create(ticket=ticket, code_scanne=jeton, resultat='valide', note=f"Entrée validée, +{points} pts")

    return Response({
        'resultat': 'valide',
        'message': f"Accès autorisé. +{points} points de fidélité crédités.",
        'points_attribues': points,
        'points_totaux': profil.points_fidelite,
    }, status=status.HTTP_200_OK)

# ── Historique des scans (toute la semaine en cours) ────
@api_view(['GET'])
def historique_scans_view(request):
    if not request.user.is_staff:
        return Response({'erreur': 'Accès réservé au staff.'}, status=status.HTTP_403_FORBIDDEN)

    aujourdhui = timezone.now().date()
    lundi = aujourdhui - timedelta(days=aujourdhui.weekday())
    scans = HistoriqueScan.objects.filter(horodatage__date__gte=lundi).order_by('-horodatage')

    data = [{
        'id': s.id,
        'horodatage': s.horodatage.isoformat(),
        'code_scanne': s.code_scanne,
        'resultat': s.resultat,
        'note': s.note,
    } for s in scans]
    return Response(data)

# ── Stock & Places (vue d'ensemble + ajustement manuel guichet) ──
@api_view(['GET'])
def stock_places_view(request):
    if not request.user.is_staff:
        return Response({'erreur': 'Accès réservé au staff.'}, status=status.HTTP_403_FORBIDDEN)

    aujourdhui = timezone.now().date()
    lundi = aujourdhui - timedelta(days=aujourdhui.weekday())
    dimanche = lundi + timedelta(days=6)

    films_data = []
    films_semaine = Film.objects.filter(
        actif_cette_semaine=True, seances__jour__range=(lundi, dimanche)
    ).distinct().prefetch_related('seances')
    for film in films_semaine:
        seances = [{
            'id': s.id, 'jour': s.jour, 'heure': s.heure, 'ville': s.ville, 'langue': s.langue,
            'places_totales': s.places_totales, 'places_vendues': s.places_vendues,
            'places_disponibles': s.places_disponibles,
        } for s in film.seances.filter(jour__range=(lundi, dimanche))]
        if not seances:
            continue
        films_data.append({
            'id': film.id, 'titre': film.titre,
            'poster': film.poster_portrait.url if film.poster_portrait else None,
            'seances': seances,
        })

    events_data = []
    for e in Evenement.objects.filter(date_event__range=(lundi, dimanche)).prefetch_related('tarifs'):
        tarifs = [{
            'id': t.id, 'label': t.label, 'places_totales': t.places_totales,
            'places_vendues': t.places_vendues, 'places_disponibles': t.places_disponibles,
        } for t in e.tarifs.all()]
        events_data.append({
            'id': e.id, 'titre': e.titre, 'ville': e.ville,
            'poster': e.poster.url if e.poster else None,
            'tarifs': tarifs,
        })

    return Response({'films': films_data, 'evenements': events_data})


@api_view(['POST'])
def ajuster_places_seance_view(request, pk):
    if not request.user.is_staff:
        return Response({'erreur': 'Accès réservé au staff.'}, status=status.HTTP_403_FORBIDDEN)
    try:
        seance = Seance.objects.get(pk=pk)
    except Seance.DoesNotExist:
        return Response({'erreur': 'Séance introuvable.'}, status=status.HTTP_404_NOT_FOUND)

    delta = int(request.data.get('delta', 0))
    nouvelle = seance.places_vendues + delta
    if nouvelle < 0:
        return Response({'erreur': 'Impossible : cela dépasserait le stock disponible.'}, status=status.HTTP_400_BAD_REQUEST)
    if nouvelle > seance.places_totales:
        return Response({'erreur': 'Impossible : cela dépasserait la capacité totale.'}, status=status.HTTP_400_BAD_REQUEST)

    seance.places_vendues = nouvelle
    seance.save()
    return Response({
        'id': seance.id, 'places_totales': seance.places_totales,
        'places_vendues': seance.places_vendues, 'places_disponibles': seance.places_disponibles,
    })


@api_view(['POST'])
def ajuster_places_tarif_view(request, pk):
    if not request.user.is_staff:
        return Response({'erreur': 'Accès réservé au staff.'}, status=status.HTTP_403_FORBIDDEN)
    try:
        tarif = TarifEvent.objects.get(pk=pk)
    except TarifEvent.DoesNotExist:
        return Response({'erreur': 'Tarif introuvable.'}, status=status.HTTP_404_NOT_FOUND)

    delta = int(request.data.get('delta', 0))
    nouvelle = tarif.places_vendues + delta
    if nouvelle < 0:
        return Response({'erreur': 'Impossible : cela dépasserait le stock disponible.'}, status=status.HTTP_400_BAD_REQUEST)
    if nouvelle > tarif.places_totales:
        return Response({'erreur': 'Impossible : cela dépasserait la capacité totale.'}, status=status.HTTP_400_BAD_REQUEST)

    tarif.places_vendues = nouvelle
    tarif.save()
    return Response({
        'id': tarif.id, 'places_totales': tarif.places_totales,
        'places_vendues': tarif.places_vendues, 'places_disponibles': tarif.places_disponibles,
    })

# ── Historique clients (toutes commandes, temps réel) ───
@api_view(['GET'])
def historique_commandes_view(request):
    if not request.user.is_staff:
        return Response({'erreur': 'Accès réservé au staff.'}, status=status.HTTP_403_FORBIDDEN)

    aujourdhui = timezone.now().date()
    lundi = aujourdhui - timedelta(days=aujourdhui.weekday())
    commandes = Commande.objects.filter(date_creation__date__gte=lundi).select_related(
        'profil__user', 'seance__film', 'tarif_event__evenement', 'tarif_film'
    ).order_by('-date_creation')

    data = []
    for c in commandes:
        if c.seance:
            titre = c.seance.film.titre
        elif c.tarif_event:
            titre = c.tarif_event.evenement.titre
        else:
            titre = '—'
        data.append({
            'id': c.id,
            'username': c.profil.user.username,
            'type_objet': c.type_objet,
            'titre': titre,
            'ville': c.get_ville_display(),
            'quantite_places': c.quantite_places,
            'montant_total': c.montant_total,
            'montant_paye': c.montant_paye,
            'statut': c.statut,
            'date_creation': c.date_creation.isoformat(),
        })
    return Response(data)

# ── Statistiques (films uniquement, 7 derniers jours) ─
@api_view(['GET'])
def stats_films_view(request):
    if not request.user.is_staff:
        return Response({'erreur': 'Accès réservé au staff.'}, status=status.HTTP_403_FORBIDDEN)

    depuis = timezone.now() - timedelta(days=7)

    commandes_payees = Commande.objects.filter(
        type_objet='film',
        statut='paye',
        date_creation__gte=depuis,
        seance__isnull=False,
    ).select_related('seance__film')

    stats_par_film = {}
    for commande in commandes_payees:
        film = commande.seance.film
        if film.id not in stats_par_film:
            stats_par_film[film.id] = {
                'film_id': film.id,
                'titre': film.titre,
                'poster': film.poster_portrait.url if film.poster_portrait else None,
                'billets': 0,
                'recette': 0,
            }
        stats_par_film[film.id]['billets'] += commande.quantite_places
        stats_par_film[film.id]['recette'] += commande.montant_total

    resultats = list(stats_par_film.values())

    return Response({
        'par_billets': sorted(resultats, key=lambda x: x['billets'], reverse=True),
        'par_recette': sorted(resultats, key=lambda x: x['recette'], reverse=True),
    })

from .models import ProgrammeAffiche
from .serializers import ProgrammeAfficheSerializer, ProgrammeAfficheCreateSerializer

class ProgrammeAfficheView(generics.RetrieveAPIView):
    serializer_class = ProgrammeAfficheSerializer
    permission_classes = [AllowAny]

    def get_object(self):
        ville = self.request.query_params.get('ville', 'PN')
        return ProgrammeAffiche.objects.filter(
            ville__in=[ville, 'both']
        ).order_by('-date_upload').first()

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return Response(None, status=status.HTTP_204_NO_CONTENT)
        return Response(self.get_serializer(instance).data)


class ProgrammeAfficheCreateView(generics.CreateAPIView):
    queryset = ProgrammeAffiche.objects.all()
    serializer_class = ProgrammeAfficheCreateSerializer
    permission_classes = [IsAdminUser]
    parser_classes = [MultiPartParser, FormParser]