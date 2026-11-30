# Plan de Implementación del Upgrade del Harness de Ingeniería AI DANKASTUR

> **Para agentes ejecutores:** implementar tarea por tarea con `superpowers:subagent-driven-development` (recomendado) o `superpowers:executing-plans`. Los pasos usan casillas `- [ ]`.

**Objetivo:** completar incrementalmente seguridad, coordinación, evaluación, gestión de skills, plugin, consistencia de agentes, CI Windows/Linux y documentación sin perder trabajo existente.

**Arquitectura:** preservar las implementaciones locales de Python stdlib, PowerShell 5.1 y Node; extender sus contratos/tests solo donde la auditoría pruebe brechas. Usar OpenCode 1.19.5 como runtime pin, mantener el modelo y dependencias y etiquetar honestamente pruebas estáticas, evaluaciones no ejecutadas y límites de aislamiento.

**Stack:** Python stdlib + unittest; PowerShell 5.1; Node.js/ESM integrado; Git; OpenCode 1.19.5; GitHub Actions Linux y Windows.

**Diseño:** `docs/superpowers/specs/2026-11-29-dankastur-harness-upgrade-design.md`

## Restricciones globales

- Preservar todos los cambios existentes en `main` y el worktree `harness-focused-upgrade`; no asumir que archivos sin seguimiento son descartables.
- Mantener OpenCode `1.19.5`, modelo `9router-local/guwehj`, dependencias pin y perfil default `full`.
- No instalar dependencias nuevas, cambiar credenciales, ejecutar modelo en vivo, desplegar, publicar, committear ni pushear.
- No eliminar worktrees, ramas ni archivos de usuario; no ejecutar operaciones destructivas de datos o infraestructura.
- Force-push e historial Git destructivo deben ser `deny`, incluso en auto mode; otras operaciones destructivas/irreversibles requieren aprobación explícita, con el riesgo de auto mode documentado.
- No llamar sandbox a permisos, límites de ruta, directorios temporales, locks ni worktrees.
- Quick Mode permanece liviano; solo tareas multi-paso usan ledger.
- Tests de contrato estáticos no se etiquetan como behavior tests.

## Modos de fallo a cubrir (Review Focus)

1. Regla amplia posterior permite una operación peligrosa o `ask` queda autoaprobado: fijar precedencia y casos `deny` en Task 1.
2. Regla de path no bloquea el mismo acceso por Bash/plugin/MCP: comprobar que la documentación y reporte no afirman aislamiento; Task 1.
3. Claim vencido, rutas glob/prefijos solapados o carrera permiten ownership contradictorio: tests de concurrencia/recuperación y alcance en Task 2.
4. Evaluación termina en error/timeout o path/symlink fuera del workspace y aun así informa PASS, o deja procesos descendientes: Task 3.
5. Sync/setup sobrescribe cambios del repo, sigue symlinks o elimina skills ajenos en Windows: Task 4.

---

### Tarea 1: Política de permisos y evidencia de seguridad

**Archivos:**
- Modificar: `opencode.jsonc`
- Modificar: `tests/test_harness.py`
- Modificar: `tests/security_command_matrix.json`
- Modificar: `scripts/validate-skills`
- Modificar: `docs/security.md`
- Verificar: definiciones bajo `agents/`

**Interfaces:** `tests/security_command_matrix.json` mantiene casos directos y clasificación explícita de formas no verificadas. El validator falla con código distinto de cero ante drift de reglas/agent matrix. `docs/security.md` separa runtime evidence, static contract y residual risks.

- [ ] **Paso 1: Añadir primero contratos faltantes**: `safe_command_policy_is_preserved`, `dangerous_git_rules_are_deny`, `destructive_local_rules_are_ask_or_explicitly_denied`, `agent_bash_boundary_matches_matrix` y `shell_indirection_is_unverified`. Afirmar precedencia desde orden JSON; no invocar comandos peligrosos.
- [ ] **Paso 2: Ejecutar** `python -m unittest tests.test_harness -v`; comprobar que los contratos nuevos fallan por los casos realmente no cubiertos, sin editar aún configuración.
- [ ] **Paso 3: Inspeccionar** `opencode.jsonc`, los 25 frontmatter de `agents/*.md` y `cmd /c "opencode debug config"`; fijar tabla efectiva de permisos y preservar comandos normales. Auditar deny/ask por orden de regla y herencia, incluido el agente primario y subagentes.
- [ ] **Paso 4: Cambiar solo reglas probadamente necesarias**: denegar force-push/`git reset --hard`/operaciones de destrucción de historial; exigir confirmación donde `ask` es la política aceptada para eliminación local, deployment production, DB destructiva, eliminación de infraestructura y publish. No intentar parser shell con glob.
- [ ] **Paso 5: Añadir casos directos representativos** para `git push -f`, `--force` en ambas posiciones, `git reset --hard`, `git clean`, `rm -r/-rf`, `Remove-Item -Recurse/-Force` en distinto orden, `del`/`erase`/`rmdir`/`rd /s`, overwrite/redirection, `cmd /c`, `powershell -Command`, chaining y script wrappers. Cada caso marca `direct_contract` o `unsupported_or_unverified`; no ejecutar acción destructiva.
- [ ] **Paso 6: Determinar el límite de behavior testing** inspeccionando interfaz no destructiva expuesta por OpenCode 1.19.5. Si el matcher no puede invocarse directamente sin añadir dependencia o hacer una llamada de modelo, registrar el bloqueo como `static contract only`; no presentar `debug config` como autorización runtime.
- [ ] **Paso 7: Documentar** threat model, boundary, matrix por agente, política de comandos, auto mode, herencia, limitaciones de Bash/shell, manual approvals y evidencia exacta en `docs/security.md`.
- [ ] **Paso 8: Ejecutar** `python scripts/validate-skills`, `python -m unittest tests.test_harness -v`, `cmd /c "opencode --version"`, `cmd /c "opencode debug config"`, `git diff --check`; registrar resultado y límites.

### Tarea 2: Ledger, locks cooperativos y worktrees por tarea

**Archivos:**
- Modificar: `scripts/orchestration.py`
- Modificar: `tests/test_orchestration.py`
- Crear solo si el ledger actual no puede integrar el flujo: `scripts/worktrees.py`
- Modificar: `agents/engineering-director.md`, `agents/engineering-manager.md`, `agents/software-engineer.md`, `agents/code-reviewer.md`, `agents/qa-engineer.md`
- Modificar: `docs/agents.md`

**Interfaces:** preservar CLI de ledger (`create`, `list`, `show`, `claim`, `transition`) y SQLite `--db`. Worktree por tarea debe tener funciones CLI `create`, `inspect` y `cleanup --dry-run`; `cleanup --confirm` es obligatorio para borrar. La base del task/worktree se fija al commit inicial y cada ruta queda dentro de raíz verificada.

- [ ] **Paso 1: Añadir tests rojos** para dos claims concurrentes de scopes solapados, scopes hermanos no solapados, patrones `**`/separadores Windows, paths excluidos, owner único, IDs inválidos, blocker sin razón, dependencia incompleta y transiciones `DONE` sin evidencia.
- [ ] **Paso 2: Ejecutar** `python -m unittest tests.test_orchestration -v`; comprobar fallos nuevos antes de implementación.
- [ ] **Paso 3: Corregir únicamente las invariantes fallidas** en ledger: validación estricta de status/dependencies/scope, comparación de prefijos/globs que respete separadores, exclusiones y transacción `BEGIN IMMEDIATE`; usar tablas existentes y stdlib SQLite.
- [ ] **Paso 4: Añadir tests de stale lease** por expiración y PID terminado, renovación/reclaim concurrente y liberación al pasar de `IN_PROGRESS` a revisión; probar con DB temporal y procesos de test, nunca DB de usuario.
- [ ] **Paso 5: Ejecutar** `python -m unittest tests.test_orchestration -v`; verificar todos los estados se recuperan después de reabrir la DB.
- [ ] **Paso 6: Probar un repositorio Git temporal** para worktree de task: branch `task/<ID>`, baseline registrado, segundo editor detectado, cambios sin commit preservados, conflicto de integración detectable y tests definidos no inferidos como ejecutados. La creación/inspección no toca `.worktrees/harness-focused-upgrade`.
- [ ] **Paso 7: Implementar worktree manager solo si los tests prueban conexión real con IDs del ledger**. Limitar todos los paths resueltos a raíz de repo/worktree; cleanup solo muestra plan por defecto y requiere `--confirm`; no usar `reset --hard` ni borrar ramas. Si Git disponible no permite comprobar conflicto de forma segura, informar BLOCKED y mantener integración manual.
- [ ] **Paso 8: Ajustar prompts/documentación**: un owner por task, dependencias resueltas, alcance, exclusiones, revisión independiente, QA con comandos/resultados, cuatro modos estandarizados, `DONE` con evidencia y bloqueo con razón. Señalar que el ledger lock es cooperativo; solo worktree separa filesystem de tareas.
- [ ] **Paso 9: Ejecutar** `python -m unittest tests.test_orchestration -v`, `python scripts/orchestration.py list` con DB temporal/solo lectura y `git diff --check`.

### Tarea 3: Evaluación determinística y runner seguro

**Archivos:**
- Modificar: `evals/runner/run.py`
- Modificar: `tests/test_eval_runner.py`
- Modificar: `docs/evaluation.md`
- Crear: `evals/fixtures/{simple-bug,api-feature,database-migration,refactor,security,frontend,orchestration}/` con baseline pequeño, task spec, test y grader por fixture
- Mantener/ajustar: `evals/tasks/EVAL-001.json`

**Interfaces:** `validate`, `list`, `run`, `run-task`, `validate-task`, `report` siguen siendo comandos CLI. Los graders devuelven `PASS`, `FAIL` o `INCONCLUSIVE`; invocation smoke sigue siendo `ungraded`. Cada fixture incluye `task.json` (ID, baseline SHA-256, prompt, expected behavior, comandos, scope, non-goals) y un baseline autocontenido. Runner usa `--timeout`, cap total de salida y opt-in explícito para invocation/modelo o command graders.

- [ ] **Paso 1: Añadir tests rojos** para fixture snapshot baseline hash incorrecto/correcto, grader PASS/FAIL/INCONCLUSIVE, paths absolutos/`..`/symlink escape, archivo fuera de scope, baseline no restaurado, error/timeout/ambiente faltante, output total excedido, credenciales ausentes del reporte y proceso descendiente limpiado.
- [ ] **Paso 2: Ejecutar** `python -m unittest tests.test_eval_runner -v`; comprobar que los casos nuevos detectan huecos sin llamadas de provider.
- [ ] **Paso 3: Acordar formato mínimo de fixture** y validar schema stdlib; calcular hash determinista de archivos baseline, rechazar enlaces/symlinks y resolver toda ruta bajo directorio fixture/workspace.
- [ ] **Paso 4: Implementar grader** de fixture: preparar workspace temporal recién creado, restaurar snapshot baseline, verificar hash, ejecutar solo comandos del fixture explícitamente autorizados, comparar scope y devolver `INCONCLUSIVE` si entorno/ejecución no permite probar criterio. Timeout/error de grader nunca equivale a PASS.
- [ ] **Paso 5: Endurecer** `bounded_process`: límite agregado para stdout+stderr, timeout, limpieza del proceso y descendientes (grupo POSIX; mecanismo Windows probado), `shell=False`, log estructurado acotado y salida no persistida que pueda contener secretos. No afirmar aislamiento OS.
- [ ] **Paso 6: Endurecer Windows executable resolution** para `.cmd` sin pasar entrada no confiable a shell; probar `opencode.cmd` y `npm.cmd` fake/fixture, `.exe` adyacente y shim no reconocido.
- [ ] **Paso 7: Ejecutar** `python -m unittest tests.test_eval_runner -v` y repetir en Windows CI; verificar cleanup de paths creados por el propio test.
- [ ] **Paso 8: Añadir 7 fixtures pequeños** para categorías requeridas; cada uno contiene baseline, comportamiento esperado, test reproducible, grader determinista, scope permitido/no permitido y non-goals. Sin proveedor externo ni credenciales.
- [ ] **Paso 9: Añadir métricas derivables** al reporte solo para trials graded: pass@1, pass@k y all-trials-success con denominadores visibles; marcar token/cost/retry/defect/latency como unavailable si la fuente no es verificable. No rankear modelos ni cambiar default.
- [ ] **Paso 10: Ejecutar** `python evals/runner/run.py validate`, `python evals/runner/run.py validate-task --task evals/tasks/EVAL-001.json`, validación de cada fixture, `python -m unittest tests.test_eval_runner -v` y `git diff --check`. No ejecutar `run` o `run-task` con modelo sin aprobación explícita en esa invocación.
- [ ] **Paso 11: Documentar** categorías, fórmula/métrica, input/output disponible, estado de cada fixture, opt-in, costos no medidos, tratamiento de secretos, límites de temp dirs, límites de proceso y diferencias evaluación determinística vs CLI smoke.

### Tarea 4: Manifest/profiles, setup y sincronización segura

**Archivos:**
- Modificar: `skills/manifest.json`
- Modificar: `scripts/skill_profiles.py`
- Modificar: `tests/test_skill_profiles.py`
- Modificar: `scripts/setup.ps1`
- Modificar: `scripts/sync.ps1`
- Modificar: `.gitignore`
- Crear: `tests/windows-smoke.ps1`
- Modificar: `README.md`
- Crear si falta: `docs/skills-management.md`, `docs/setup.md`, `docs/troubleshooting.md`

**Interfaces:** preservar `setup.ps1 -DryRun -SkillProfile full|core|extended|heavy|custom -Skills ...`; default `full`. Preservar `sync.ps1 -DryRun`; añadir modo de resolución explícita de conflicto, sin borrado repo-only. Manifiesto describe IDs/path/category/profile membership/dependencies/provenance/requiredness sin duplicar descripción ya canónica en `SKILL.md`.

- [ ] **Paso 1: Ampliar tests de manifest** para ID único, path/`SKILL.md` existente, profile desconocido/vacío, dependencia faltante/circular, mapping duplicado, default full y skill requerido/optional; retener selección existente.
- [ ] **Paso 2: Ejecutar** `python -m unittest tests.test_skill_profiles -v`; verificar que nuevos contratos fallan cuando se altera fixture local temporal.
- [ ] **Paso 3: Implementar validación stdlib** del manifiesto sin crear inventario redundante por skill: obtener description de frontmatter, declarar path/provenance repository y validar dependencias/perfiles cuando sean declaradas.
- [ ] **Paso 4: Añadir tests** de idempotencia y copia/actualización de contenido gestionado, preservación de skill custom y colisión sin marker, dry-run sin escritura, cambios de perfil sin prune, marker corrupto sin overwrite y exclusión cache/generated/artifact.
- [ ] **Paso 5: Ajustar** setup para usar la misma definición de perfiles, filtrar symlinks/artefactos y reportar create/update/skip sin borrar skills no seleccionados o no gestionados.
- [ ] **Paso 6: Añadir tests Windows de sync** con directorios fixture: ruta fuera de repo, symlink que apunta fuera, `node_modules`, `.pyc`, `.DS_Store`, marker local, estructura anidada, dos archivos con mismo basename en carpetas distintas, conflicto live-vs-repo, y repo-only file preservado.
- [ ] **Paso 7: Hacer sync conservador**: validar destino canónico dentro de raíz; ignorar links sin seguir; excluir cache/secrets/machine-local; reportar conflictos y omitir overwrite por defecto; solo resolver conflicto con opción explícita, siempre sin borrar archivos repository-only.
- [ ] **Paso 8: Agregar `.gitignore`** para artefactos verificados como generados (`.ai/`, worktree/cache apropiadamente acotados, `.DS_Store`, caches Python/Node/Playwright y outputs temporales). No desrastrear ni borrar artefactos existentes sin evidencia de que no se requieren.
- [ ] **Paso 9: Ejecutar setup/sync dry-run** en PowerShell 5.1 sobre fixtures temporales; comprobar código de salida, rutas impresas, sin escrituras fuera del fixture y sin modificaciones de PATH/global config.
- [ ] **Paso 10: Ejecutar** `python scripts/skill_profiles.py validate`, `python -m unittest tests.test_skill_profiles -v`, `powershell -NoProfile -File tests/windows-smoke.ps1` en runner Windows, y `git diff --check`.
- [ ] **Paso 11: Documentar** perfiles, custom selection, ownership marker, dry-run, resolución de conflictos, límites de sync, setup idempotente y compatibilidad Windows.

### Tarea 5: CBM plugin: ciclo de proceso, validación y tests de plataforma

**Archivos:**
- Modificar: `plugins/cbm-augment.ts`
- Modificar: `plugins/cbm-augment-process.mjs`
- Modificar: `tests/test_plugin_process.mjs`

**Interfaces:** `augment(payload, options={}) -> Promise<string>` y `createHooks(ctx, augmentFn=augment) -> Hooks`; ante fallo retorna `''`. Limitar timeout <= 10 s, stdout <= 256 KiB y augmentation <= 12,000 caracteres salvo que el test fije límites menores.

- [ ] **Paso 1: Añadir tests rojos** para spawn throw/error event, stdin error, nonzero exit, `exit` seguido de `close`, malformed JSON, context tipo inválido, output oversize, timeout, proceso terminado, límites env inválidos y hooks de distintas sesiones.
- [ ] **Paso 2: Ejecutar** `node --test tests/test_plugin_process.mjs`; confirmar fallos nuevos.
- [ ] **Paso 3: Modificar** lifecycle de `augment` para settled-once, timer/handlers limpiados, cierre seguro de stdin/stdout/stderr y fallback vacío, sin log de payload, comandos, credenciales ni stderr crudo.
- [ ] **Paso 4: Resolver executable Windows** evitando `shell:true` con `CBM_BIN` no validado; soportar shim npm validado con argumento fijo `hook-augment` o bloquearlo con diagnóstico si no hay resolución segura. Testear paths con espacios y shim falso.
- [ ] **Paso 5: Rechazar salida** JSON malformada/shape inesperado/extra no string y truncar contexto al límite; no permitir augmentation arbitraria de tamaño no acotado.
- [ ] **Paso 6: Ejecutar** `node --test tests/test_plugin_process.mjs` en Linux y Windows, además de `git diff --check`; registrar cualquier plataforma no probada como partial.

### Tarea 6: Validador de referencias y consistencia de roles

**Archivos:**
- Modificar: `scripts/validate-skills`
- Crear: `tests/test_agent_references.py` o añadir casos a `tests/test_harness.py` si el módulo no crece en exceso
- Modificar solo referencias confirmadas en: `agents/*.md`, `AGENTS.md`, `docs/agents.md`, `skills/it-leader-orchestration/SKILL.md` y otras rutas identificadas
- Modificar: `skills/it-leader-orchestration/SKILL.md`

**Interfaces:** `python scripts/validate-skills` conserva exit 0/1; nuevos chequeos validan nombre de agente en frontmatter/routing/sintaxis de handoff y referencias explícitas a skills existentes. No escanean `.worktrees`, `node_modules`, assets, ejemplos externos ni textos con nombres como contenido no ejecutable sin clasificarlos.

- [ ] **Paso 1: Inventariar** las 25 definiciones y skill inventory real desde filesystem, ignorando `.worktrees`/cache; recopilar referencias con grep con archivo y línea. Auditar los 394 `SKILL.md` al menos por menciones explícitas de agentes, no por palabras comunes.
- [ ] **Paso 2: Añadir fixtures de validator** con agente presente/ausente, skill presente/ausente, alias `@` que no es agente, referencia válida en texto/code example, y referencia desactualizada en contrato de routing.
- [ ] **Paso 3: Ejecutar** `python -m unittest tests.test_agent_references -v`; comprobar fallos del parser antes de ampliarlo.
- [ ] **Paso 4: Implementar** reconocimiento acotado de referencias explícitas (`@agent`, `agents/<id>.md`, campo agent explícito), deduplicar y reportar archivo/línea; validar skill refs solo en expresiones declarativas conocidas. No usar reemplazos globales.
- [ ] **Paso 5: Corregir** referencias confirmadas contra los 25 nombres reales; armonizar Quick/Standard/Full Team/Incident y handoff en Director/manager/orchestration skill; preservar modelos por herencia y scopes de lectura.
- [ ] **Paso 6: Validar** ausencia de referencias agent/skill no resueltas según el parser definido; reportar excepciones explícitas y limitaciones. Ejecutar `python scripts/validate-skills`, tests nuevos y `git diff --check`.

### Tarea 7: CI Linux y Windows, retirar Playwright de muestra irrelevante

**Archivos:**
- Modificar: `.github/workflows/harness-validation.yml`
- Modificar o eliminar solo si no tiene objetivo de UI real: `.github/workflows/playwright.yml`
- Inspeccionar/eliminar en mismo cambio si procede: `tests/example.spec.ts`, `playwright.config.ts`, `package.json`, `package-lock.json`
- Crear/modificar: `tests/windows-smoke.ps1`

**Interfaces:** workflow triggers mantienen checkout read-only, no secrets, sin modelo/deploy/git mutation. Jobs Linux y Windows ejecutan validadores equivalentes; Windows usa PowerShell 5.1 explícito.

- [ ] **Paso 1: Inspeccionar** `tests/example.spec.ts`, config Playwright y package scripts/deps para confirmar si existe UI del repo o solo `playwright.dev`; no instalar ni modificar deps.
- [ ] **Paso 2: Completar primero tests de CI**: Linux contract/agent/skill manifest/security fixture/Python/Node/plugin; Windows Python/Node, parser PS 5.1, setup/sync dry-run, `.cmd` resolver, paths y cleanup fixture.
- [ ] **Paso 3: Ejecutar localmente** los comandos exactos del workflow en Linux/dev context disponible y Windows PowerShell 5.1; los comandos/steps no disponibles se registran BLOCKED, no omitidos en silencio.
- [ ] **Paso 4: Retirar** workflow/test Playwright de sitio genérico y su dependencia exclusiva si la auditoría demuestra que no hay UI; no editar lockfile si la dependencia también se usa en otra funcionalidad.
- [ ] **Paso 5: Ejecutar** todos los pasos Linux y Windows por última vez; revisar `git diff -- .github/workflows` y `git diff --check`.

### Tarea 8: Documentación, gobernanza y reporte final basado en evidencia

**Archivos:**
- Modificar: `README.md`, `AGENTS.md`, `docs/agents.md`, `docs/security.md`, `docs/evaluation.md`
- Crear solo páginas necesarias del objetivo: `docs/architecture.md`, `docs/orchestration.md`, `docs/skills-management.md`, `docs/setup.md`, `docs/troubleshooting.md`
- Modificar si hay campo de versión existente: `package.json`, `scripts/setup.ps1`, docs de versión; no cambiar pins en esta tarea

**Interfaces:** documentación marca `Implemented`, `Partially implemented`, `Planned`, `Unsupported`; reportes usan solo evidencia disponible y explicitan `not run`/`BLOCKED`.

- [ ] **Paso 1: Escribir docs** de arquitectura/roles, routing/modes, task lifecycle/ownership/worktree, integration/QA evidence, security matrix/boundary, skill profiles/sync/setup, evaluation, CI y known limitations basadas en implementación de tareas anteriores.
- [ ] **Paso 2: Auditar** consistencia README ↔ docs ↔ scripts/version pins, incluyendo Node/npm/OpenCode/plugins/MCP/model IDs; registrar provenance y fuentes exactas sin actualizar versiones.
- [ ] **Paso 3: Ejecutar** todos los comandos de verificación del plan y guardar outputs en el informe conversacional; no escribir métricas no obtenidas.
- [ ] **Paso 4: Revisar** status, diff, todos los untracked y worktree alternativo; comprobar que no se modificaron secretos ni paths fuera de repo y que todo cambio preexistente sigue presente.
- [ ] **Paso 5: Preparar reporte final** con matriz de estado por Security/ledger/worktree/evaluation/skills/CBM/agent consistency/CI, evidencia exacta, riesgos remanentes, archivos y conteos. No commit/push.

## Gates de verificación

- Cada tarea ejecuta su set de tests antes de iniciar otra.
- Suite base requerida: `python scripts/validate-skills`; `python scripts/skill_profiles.py validate`; `python -m unittest discover -s tests -p "test_*.py" -v`; `node --test tests/test_plugin_process.mjs`; `python evals/runner/run.py validate`; `python evals/runner/run.py validate-task --task evals/tasks/EVAL-001.json`; `git diff --check`.
- Verificación runtime de config: `cmd /c "opencode --version"` debe indicar `1.19.5`; `cmd /c "opencode debug config"` debe resolver config sin error. Esto no sustituye autorización behavior test.
- Windows PowerShell 5.1 y GitHub Actions Windows se reportan separadamente; no decir que un test Windows pasó hasta observar su resultado.
- Evaluación de modelo en vivo no se ejecuta sin aprobación explícita para esa ejecución.
- No se requiere ni permite commit automático.

## Revisión propia del plan

- **Cobertura:** fases 0–6 quedan en tarea 1–8; tareas 1/2/3/4/5/6/7 cubren permisos, ledger/worktree, evaluación, skills/setup/sync, plugin, consistencia, CI; tarea 8 cubre docs/gobernanza/reporte.
- **Límite reconocido:** matcher behavior test puede quedar bloqueado si no hay interfaz side-effect-free de 1.19.5. El plan no falsifica esta evidencia; tests estáticos se nombran con precisión.
- **Aislamiento:** ledger ownership es cooperativo; worktree manager queda condicionado a prueba real y no limpiará worktree previo.
- **Ejecución:** ningún paso realiza live model/provider call, commit, push, deployment o limpieza destructiva.
- **Working tree:** tarea 7/8 exige revisar cambios existentes; no se descarta ni restaura ningún archivo sin autorización.
