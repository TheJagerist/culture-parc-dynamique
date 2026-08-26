from rest_framework import serializers
from .models import (
    Film, Seance, Evenement, TarifEvent, TarifFilm,
    Commande, Ticket, Profil,
)



class SeanceSerializer(serializers.ModelSerializer):
    places_disponibles = serializers.ReadOnlyField()

    class Meta:
        model = Seance
        fields = ['id', 'jour', 'heure', 'ville', 'langue', 'places_totales', 'places_vendues', 'places_disponibles', 'nouveau']

class SeanceCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seance
        fields = ['id', 'film', 'jour', 'heure', 'ville', 'langue', 'places_totales', 'nouveau']

class FilmSerializer(serializers.ModelSerializer):
    seances = SeanceSerializer(many=True, read_only=True)
    poster_portrait = serializers.SerializerMethodField()
    poster_paysage = serializers.SerializerMethodField()

    class Meta:
        model = Film
        fields = [
            'id', 'titre', 'genre', 'synopsis', 'acteurs', 'duree',
            'poster_portrait', 'poster_paysage', 'type_tarif', 'nouveau' ,
            'age_minimum', 'actif_cette_semaine', 'seances',
            'bande_annonce',
        ]

    def get_poster_portrait(self, obj):
        if not obj.poster_portrait:
            return None
        request = self.context.get('request')
        url = obj.poster_portrait.url
        return request.build_absolute_uri(url) if request else url
    bande_annonce = serializers.SerializerMethodField()

    def get_bande_annonce(self, obj):
        if not obj.bande_annonce:
            return None
        request = self.context.get('request')
        url = obj.bande_annonce.url
        return request.build_absolute_uri(url) if request else url

    def get_poster_paysage(self, obj):
        if not obj.poster_paysage:
            return None
        request = self.context.get('request')
        url = obj.poster_paysage.url
        return request.build_absolute_uri(url) if request else url

class TarifEventSerializer(serializers.ModelSerializer):
    places_disponibles = serializers.ReadOnlyField()

    class Meta:
        model = TarifEvent
        fields = ['id', 'label', 'prix', 'places_totales', 'places_vendues', 'places_disponibles']


class EvenementSerializer(serializers.ModelSerializer):
    tarifs = TarifEventSerializer(many=True, read_only=True)
    poster = serializers.SerializerMethodField()

    class Meta:
        model = Evenement
        fields = [
            'id', 'titre', 'type_evenement', 'description', 'poster',
            'ville', 'date_event', 'heure_event', 'entree_libre', 'tarifs',
        ]

    def get_poster(self, obj):
        if not obj.poster:
            return None
        request = self.context.get('request')
        url = obj.poster.url
        return request.build_absolute_uri(url) if request else url


class CommandeSerializer(serializers.ModelSerializer):
    reste_a_payer = serializers.ReadOnlyField()

    class Meta:
        model = Commande
        fields = [
            'id', 'type_objet', 'seance', 'tarif_event', 'tarif_film', 'ville',
            'quantite_places', 'montant_total', 'montant_paye',
            'statut', 'moyen_paiement', 'telephone_paiement',
            'reste_a_payer', 'date_creation',
        ]
        read_only_fields = ['statut', 'montant_paye', 'date_creation', 'montant_total']

    def validate(self, data):
        type_objet = data.get('type_objet')

        if type_objet == 'film':
            seance = data.get('seance')
            tarif_film = data.get('tarif_film')
            if not seance or not tarif_film:
                raise serializers.ValidationError("Une séance et un tarif film sont requis pour une commande de film.")
            if tarif_film.applicable_a != seance.film.type_tarif:
                raise serializers.ValidationError(
                    f"Le tarif « {tarif_film.label} » ne s'applique pas à ce film "
                    f"(actuellement classé « {seance.film.get_type_tarif_display()} »)."
                )
        elif type_objet == 'evenement':
            tarif_event = data.get('tarif_event')
            if not tarif_event:
                raise serializers.ValidationError("Un tarif événement est requis pour une commande d'événement.")

        return data

    def create(self, validated_data):
        quantite = validated_data.get('quantite_places', 1)
        if validated_data.get('tarif_film'):
            validated_data['montant_total'] = validated_data['tarif_film'].prix * quantite
        elif validated_data.get('tarif_event'):
            validated_data['montant_total'] = validated_data['tarif_event'].prix * quantite
        return super().create(validated_data)

class ProfilSerializer(serializers.ModelSerializer):
    prenom = serializers.CharField(source='user.first_name', read_only=True)
    nom = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)

    class Meta:
        model = Profil
        fields = ['id', 'prenom', 'nom', 'email', 'telephone', 'points_fidelite', 'date_inscription']

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password


class InscriptionSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    telephone = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password', 'telephone']

    def create(self, validated_data):
        telephone = validated_data.pop('telephone', '')
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        user.profil.telephone = telephone
        user.profil.save()
        return user

class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ['id', 'jeton_uuid', 'type_jeton', 'statut', 'date_generation']

class CommandeDetailSerializer(serializers.ModelSerializer):
    reste_a_payer = serializers.ReadOnlyField()
    titre = serializers.SerializerMethodField()
    poster = serializers.SerializerMethodField()
    date_seance = serializers.SerializerMethodField()
    heure_seance = serializers.SerializerMethodField()
    ville_label = serializers.SerializerMethodField()
    tarif_label = serializers.SerializerMethodField()
    tickets = TicketSerializer(many=True, read_only=True)
    points_gagnes = serializers.SerializerMethodField()

    class Meta:
        model = Commande
        fields = [
            'id', 'type_objet', 'ville', 'ville_label', 'quantite_places',
            'montant_total', 'montant_paye', 'reste_a_payer', 'statut',
            'date_creation', 'titre', 'poster', 'date_seance', 'heure_seance',
            'tarif_label', 'tickets', 'points_gagnes',
        ]

    def get_titre(self, obj):
        if obj.seance:
            return obj.seance.film.titre
        if obj.tarif_event:
            return obj.tarif_event.evenement.titre
        return '—'

    def get_poster(self, obj):
        request = self.context.get('request')
        img = None
        if obj.seance and obj.seance.film.poster_portrait:
            img = obj.seance.film.poster_portrait
        elif obj.tarif_event and obj.tarif_event.evenement.poster:
            img = obj.tarif_event.evenement.poster
        if not img:
            return None
        return request.build_absolute_uri(img.url) if request else img.url

    def get_date_seance(self, obj):
        if obj.seance:
            return obj.seance.jour
        if obj.tarif_event:
            return obj.tarif_event.evenement.date_event
        return None

    def get_heure_seance(self, obj):
        if obj.seance:
            return obj.seance.heure
        if obj.tarif_event:
            return obj.tarif_event.evenement.heure_event
        return None

    def get_ville_label(self, obj):
        return dict(Commande.VILLE_CHOICES).get(obj.ville, obj.ville)

    def get_tarif_label(self, obj):
        if obj.tarif_film:
            return obj.tarif_film.label
        if obj.tarif_event:
            return obj.tarif_event.label
        return '—'

    def get_points_gagnes(self, obj):
        return sum(p.points_attribues for p in obj.points_logs.all())



class FilmCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Film
        fields = [
            'id', 'titre', 'genre', 'synopsis', 'acteurs', 'duree',
            'poster_portrait', 'poster_paysage', 'bande_annonce',
            'type_tarif', 'age_minimum', 'actif_cette_semaine', 'nouveau' ,
        ]


class TarifEventCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TarifEvent
        fields = ['id', 'evenement', 'label', 'prix', 'places_totales']


class EvenementCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evenement
        fields = [
            'id', 'titre', 'type_evenement', 'description', 'poster',
            'ville', 'date_event', 'heure_event', 'entree_libre',
        ]

from .models import ProgrammeAffiche

class ProgrammeAfficheSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = ProgrammeAffiche
        fields = ['id', 'image','ville', 'date_upload']

    def get_image(self, obj):
        if not obj.image:
            return None
        request = self.context.get('request')
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url


class ProgrammeAfficheCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgrammeAffiche
        fields = ['id', 'image','ville']

FilmSerializer.Meta.fields