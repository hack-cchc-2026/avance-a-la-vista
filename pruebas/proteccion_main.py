"""Consulta de solo lectura para G1. Requiere gh autenticado en github.com."""
import json
import subprocess
import sys

REPO = "hack-cchc-2026/avance-a-la-vista"
CONSULTA = """
query($owner:String!, $repo:String!) {
  repository(owner:$owner, name:$repo) {
    viewerPermission
    viewerCanAdminister
    ref(qualifiedName:"refs/heads/main") {
      target { oid }
      branchProtectionRule {
        pattern requiresApprovingReviews requiredApprovingReviewCount
        requiresCodeOwnerReviews dismissesStaleReviews requiresConversationResolution
        isAdminEnforced allowsDeletions allowsForcePushes lockBranch restrictsPushes
        bypassForcePushAllowances(first:1) { totalCount }
        bypassPullRequestAllowances(first:2) {
          totalCount nodes { actor { __typename ... on User { login } } }
        }
      }
    }
    object(expression:"refs/heads/main:.github/CODEOWNERS") { ... on Blob { text } }
  }
}
"""


def api(*args):
    salida = subprocess.run(
        ["gh", "api", "--hostname", "github.com", *args],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(salida.stdout)


def comprobar(repo, permiso, errores, reglas):
    propietarios = (repo.get("object") or {}).get("text") or ""
    patrones = [linea.split() for linea in propietarios.splitlines()
                if linea.strip() and not linea.lstrip().startswith("#")]
    yield "CODEOWNERS de main asigna todos los archivos a @fsmw", (
        patrones == [["*", "@fsmw"]] and errores == []
    )
    yield "@fsmw puede revisar como propietario", permiso in {"write", "maintain", "admin"}
    # Una regla heredada puede exigir otra aprobación incluso a quien tiene excepción.
    yield "Sin reglas adicionales que requieran revisión manual de compatibilidad", not reglas
    regla = repo["ref"]["branchProtectionRule"] or {}
    yield "Regla clásica para main", regla.get("pattern") == "main"
    yield "PR con una aprobación del propietario", (
        regla.get("requiresApprovingReviews") is True
        and regla.get("requiredApprovingReviewCount") == 1
        and regla.get("requiresCodeOwnerReviews") is True
    )
    yield "Cambios invalidan aprobaciones", regla.get("dismissesStaleReviews") is True
    yield "Conversaciones resueltas", regla.get("requiresConversationResolution") is True
    yield "Administradores sujetos a la regla", regla.get("isAdminEnforced") is True
    excepciones = regla.get("bypassPullRequestAllowances") or {}
    yield "Solo @fsmw tiene excepción de PR", (
        excepciones.get("totalCount") == 1
        and excepciones.get("nodes") == [{"actor": {"__typename": "User", "login": "fsmw"}}]
    )
    yield "Borrado bloqueado", regla.get("allowsDeletions") is False
    yield "Push forzado bloqueado sin excepciones", (
        regla.get("allowsForcePushes") is False
        and (regla.get("bypassForcePushAllowances") or {}).get("totalCount") == 0
    )
    yield "Sin bloqueo de rama ni restricciones de escritura por actor", (
        regla.get("lockBranch") is False and regla.get("restrictsPushes") is False
    )


def main():
    owner, nombre = REPO.split("/")
    try:
        repo = api("graphql", "-f", "query=" + CONSULTA, "-f", "owner=" + owner,
                   "-f", "repo=" + nombre)["data"]["repository"]
        base = "repos/" + REPO
        permiso = api(base + "/collaborators/fsmw/permission")["permission"]
        errores = api(base + "/codeowners/errors?ref=main")["errors"]
        reglas = api(base + "/rules/branches/main")
        print(REPO, "main", repo["ref"]["target"]["oid"])
        print("Rol de consulta", repo["viewerPermission"], "admin", repo["viewerCanAdminister"])
        print("Reglas adicionales", [r["type"] for r in reglas])
        resultados = list(comprobar(repo, permiso, errores, reglas))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        print("Consulta incompleta. Revisa gh, conexión y permisos de lectura.", file=sys.stderr)
        return 2
    for nombre, cumple in resultados:
        print("OK" if cumple else "REVISAR", nombre)
    return int(not all(cumple for _, cumple in resultados))


if __name__ == "__main__":
    sys.exit(main())
