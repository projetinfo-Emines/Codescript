"""Inscrit sur place les participants identifiés ayant déjà un pointage valide."""
from django.core.management.base import BaseCommand, CommandError

from agent_inbox.regularisation import pointages_sans_inscription, regulariser_un_pointage


class Command(BaseCommand):
    help = ('Régulariser les pointages validés sans inscription. '
            'Lecture seule par défaut ; --apply pour créer les inscriptions.')

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true',
                            help='Créer les inscriptions sur place manquantes.')
        parser.add_argument('--formation', type=int,
                            help='Limiter à une formation (id_formation).')
        parser.add_argument('--limit', type=int, default=100,
                            help='Nombre maximal de pointages à examiner (1-500).')

    def handle(self, *args, **opts):
        limit = opts['limit']
        if not 1 <= limit <= 500:
            raise CommandError('--limit doit être compris entre 1 et 500.')
        if opts['formation'] is not None and opts['formation'] <= 0:
            raise CommandError('--formation doit être un entier positif.')
        # Matérialiser les PK avant écriture pour éviter de modifier le queryset
        # qui sélectionne précisément les inscriptions manquantes.
        points = list(pointages_sans_inscription(opts['formation'])[:limit + 1])
        candidates = points[:limit]
        for p in candidates:
            if not opts['apply']:
                self.stdout.write(
                    f'SIMULATION : pointage #{p.pk} : {p.id_participant.nom_complet} '
                    f'— {p.id_formation.nom_formation} -> inscription sur_place'
                )
                continue
            result = regulariser_un_pointage(p.pk)
            self.stdout.write(
                f'{result["etat"].upper()} : pointage #{p.pk}, '
                f'inscription #{result["inscription_id"]}'
                + (' ; ancienne alerte résolue' if result['alerte_soldee'] else '')
            )
        self.stdout.write(self.style.SUCCESS(
            f'{"TERMINÉ" if opts["apply"] else "SIMULATION"} : '
            f'{len(candidates)} pointage(s) examiné(s). '
            + ('Aucune écriture.' if not opts['apply'] else 'Aucun pointage modifié.')
        ))
        if len(points) > limit:
            self.stdout.write('D’autres cas existent : augmenter --limit ou relancer la commande.')
