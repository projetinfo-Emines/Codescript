"""Régularisation au moment d'un pointage VALIDÉ, commune à Django et FastAPI.

La migration ne modifie pas les anciens pointages. Pour ceux-ci, utiliser
la commande explicite `agent_regulariser_inscriptions` après simulation.
"""
from django.db import migrations


INSTALLER = """
CREATE OR REPLACE FUNCTION public.um6p_inscription_sur_place_apres_pointage()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    -- Une ligne de pointage vide ne prouve pas une présence.
    -- L'identité doit être confirmée AVANT l'enregistrement du pointage.
    IF (COALESCE(NEW.entree_cci, FALSE)
        OR COALESCE(NEW.resto, FALSE)
        OR COALESCE(NEW.session, FALSE)
        OR COALESCE(NEW.nb_passages_resto, 0) > 0
        OR COALESCE(NEW.nb_presences_salle, 0) > 0) THEN
        INSERT INTO public.inscriptions
            (id_participant, id_formation, date_inscription, type_inscription, token_qr)
        VALUES
            (NEW.id_participant, NEW.id_formation, CURRENT_TIMESTAMP, 'sur_place', NULL)
        ON CONFLICT ON CONSTRAINT uq_inscription_participant_formation DO NOTHING;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS um6p_auto_inscription_pointage ON public.pointages;
CREATE TRIGGER um6p_auto_inscription_pointage
AFTER INSERT OR UPDATE OF entree_cci, resto, session,
    nb_passages_resto, nb_presences_salle
ON public.pointages
FOR EACH ROW
EXECUTE FUNCTION public.um6p_inscription_sur_place_apres_pointage();
"""

ANNULER = """
DROP TRIGGER IF EXISTS um6p_auto_inscription_pointage ON public.pointages;
DROP FUNCTION IF EXISTS public.um6p_inscription_sur_place_apres_pointage();
"""


class Migration(migrations.Migration):
    dependencies = [('agent_inbox', '0001_initial')]
    operations = [migrations.RunSQL(sql=INSTALLER, reverse_sql=ANNULER)]
