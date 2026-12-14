"""Unit tests for the Spanish (AEMPS) name list. Run: python -m unittest test_build_names_es"""
import io
import unittest

import build_names as b

NS = 'xmlns="http://schemas.aemps.es/prescripcion/aemps_prescripcion"'
PA = b"""<?xml version="1.0" encoding="UTF-8"?>
<aemps_prescripcion_principios_activos xmlns="http://schemas.aemps.es/prescripcion/aemps_prescripcion_principios_activos">
 <principiosactivos><nroprincipioactivo>1</nroprincipioactivo><principioactivo>METILFENIDATO HIDROCLORURO</principioactivo></principiosactivos>
 <principiosactivos><nroprincipioactivo>2</nroprincipioactivo><principioactivo>ATORVASTATINA CALCICA TRIHIDRATO</principioactivo></principiosactivos>
 <principiosactivos><nroprincipioactivo>3</nroprincipioactivo><principioactivo>DROSPIRENONA</principioactivo></principiosactivos>
 <principiosactivos><nroprincipioactivo>4</nroprincipioactivo><principioactivo>ETINILESTRADIOL</principioactivo></principiosactivos>
</aemps_prescripcion_principios_activos>"""


def presc(name, pas, sitreg="1", comer="1", gen="0"):
    comp = "".join(f"<composicion_pa><cod_principio_activo>{p}</cod_principio_activo></composicion_pa>" for p in pas)
    return (f"<prescription><des_nomco>{name}</des_nomco><sw_generico>{gen}</sw_generico>"
            f"<sw_comercializado>{comer}</sw_comercializado><cod_sitreg>{sitreg}</cod_sitreg>"
            f"<formasfarmaceuticas>{comp}</formasfarmaceuticas></prescription>")


XML = (f'<?xml version="1.0" encoding="UTF-8"?><aemps_prescripcion {NS}>'
       + presc("CONCERTA 27 mg COMPRIMIDOS DE LIBERACION PROLONGADA", [1])
       + presc("CONCERTA 18 mg COMPRIMIDOS DE LIBERACION PROLONGADA", [1])
       + presc("CARDYL 20 mg COMPRIMIDOS RECUBIERTOS CON PELICULA", [2])
       + presc("ATORVASTATINA CINFA 20 mg COMPRIMIDOS RECUBIERTOS CON PELICULA EFG", [2], gen="1")
       + presc("YASMIN 0,03 mg/3 mg COMPRIMIDOS RECUBIERTOS CON PELICULA", [3, 4])
       + presc("VIEJO 5 mg COMPRIMIDOS", [2], sitreg="3")
       + presc("NOVENDIDO 5 mg COMPRIMIDOS", [2], comer="0")
       + "</aemps_prescripcion>").encode()


class ESNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.es_pairs_from_files(io.BytesIO(XML), io.BytesIO(PA)))
        self.assertEqual(got["Concerta"], "Metilfenidato")
        self.assertEqual(got["Cardyl"], "Atorvastatina")
        self.assertIsNone(got["Atorvastatina"])
        self.assertNotIn("Atorvastatina Cinfa", got)
        self.assertIsNone(got["Yasmin"])
        self.assertNotIn("Viejo", got)
        self.assertNotIn("Novendido", got)


if __name__ == "__main__":
    unittest.main()
