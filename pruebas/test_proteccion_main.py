"""Casos sintéticos para el diagnóstico de la regla clásica de main."""
import unittest

from pruebas.proteccion_main import comprobar


class ProteccionMain(unittest.TestCase):
    def setUp(self):
        self.regla = dict(
            pattern="main", requiresApprovingReviews=True, requiredApprovingReviewCount=1,
            requiresCodeOwnerReviews=True, dismissesStaleReviews=True,
            requiresConversationResolution=True, isAdminEnforced=True, allowsDeletions=False,
            allowsForcePushes=False, lockBranch=False, restrictsPushes=False,
            bypassForcePushAllowances={"totalCount": 0},
            bypassPullRequestAllowances={
                "totalCount": 1, "nodes": [{"actor": {"__typename": "User", "login": "fsmw"}}]
            },
        )

    def cumple(self, texto="* @fsmw\n", permiso="write", errores=(), reglas=()):
        repo = {"ref": {"branchProtectionRule": self.regla}, "object": {"text": texto}}
        return all(ok for _, ok in comprobar(repo, permiso, list(errores), list(reglas)))

    def test_propietario(self):
        self.assertTrue(self.cumple())
        self.assertFalse(self.cumple(texto="* @fsmw\n/docs @otro"))
        self.assertFalse(self.cumple(permiso="read"))
        self.assertFalse(self.cumple(errores=["inválido"]))
        self.assertFalse(self.cumple(reglas=[{"type": "pull_request"}]))

    def test_requisitos(self):
        for campo in list(self.regla):
            with self.subTest(campo=campo):
                valor = self.regla.pop(campo)
                self.assertFalse(self.cumple())
                self.regla[campo] = valor
        self.regla = None
        self.assertFalse(self.cumple())

    def test_excepciones(self):
        excepcion = self.regla["bypassPullRequestAllowances"]
        excepcion["totalCount"] = 2
        self.assertFalse(self.cumple())
        excepcion["totalCount"] = 1
        actor = excepcion["nodes"][0]["actor"]
        actor["login"] = "otro"
        self.assertFalse(self.cumple())
        actor.update(login="fsmw", __typename="Team")
        self.assertFalse(self.cumple())
        actor["__typename"] = "User"
        self.regla["bypassForcePushAllowances"]["totalCount"] = 1
        self.assertFalse(self.cumple())
