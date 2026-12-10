# Delivery Planning — Plan de entrega y preguntas

## Sources

- [desc] Initial description: "Dividir el MVP en unidades independientes y proponer el orden de construcción; walking skeleton primero; una unidad a la vez."
- [scope] Workflow-selected scope: `feature`.

---

> Objetivo de esta etapa (última de Inception): planificar la **secuencia de Bolts** — un **Bolt** es una pasada de construcción sobre una o más unidades que termina en algo que corre, con su Definición de Hecho y una hipótesis de confianza. Units Generation fijó la topología (el DAG de dependencias); aquí se elige el **camino económico** por ese DAG (qué va primero y por qué), que es un juicio de valor humano, no derivable del DAG. Cerrar esta etapa completa Inception y abre Construcción.
>
> Punto de partida ya acordado upstream (se confirma): 9 unidades (`u1-tenants`…`u9-frontend`) con DAG acíclico; walking-skeleton-first (corte vertical integrado que valida R1/R2/R3); ritmo **una unidad a la vez (unit-major)**; un owner + agente (sin equipos múltiples, los Bolts los ejecuta el agente desarrollador AI); despliegue dev-primero con el agente que PREPARA pero no despliega.
>
> Responde cada pregunta en su línea `[Answer]:`. Puedes elegir una opción y matizarla; si prefieres que decida yo, dilo ahí.

## Q1. ¿Qué construir primero? (heurística de secuencia)

- A. **Walking-skeleton-first + riesgo-primero**: primero el corte vertical integrado mínimo que valida R1 (no sobreventa), R2 (consistencia orden↔pago) y R3 (aislamiento multi-tenant); luego las unidades por orden de dependencia atacando antes lo de mayor riesgo. Coherente con la práctica afirmada (el riesgo tiene prioridad sobre el valor visible).
- B. Valor-primero (entregar antes lo más visible para el comprador/comercio).
- C. Estricto orden topológico del DAG, sin heurística económica.
- D. No lo sé / usa A.
- X. Other (please specify)

[Answer]:  A. Walking-skeleton-first + riesgo-primero.

Construir primero el alcance mínimo integrado del walking skeleton, atravesando las unidades reales necesarias para validar R1 (prevención de sobreventa), R2 (consistencia entre orden y pago) y R3 (aislamiento multi-tenant). La secuencia debe respetar el DAG y priorizar los riesgos técnicos y funcionales de mayor impacto, especialmente aquellos cuya falla comprometería la viabilidad del MVP.

El walking skeleton será un hito de integración, no una unidad adicional. Una vez validado, se continuará ampliando las capacidades de cada unidad siguiendo el DAG y la prioridad de riesgo. El orden debe documentar el rationale de cada decisión, sin confundir dependencias técnicas con prioridad de construcción.

## Q2. ¿Usar un modelo formal de puntuación (WSJF)?

¿Quieres rankear el trabajo con un modelo tipo WSJF (valor + urgencia + reducción de riesgo ÷ tamaño)?

- A. No un WSJF formal con números; basta la heurística **walking-skeleton-first + riesgo-primero** con rationale explícito por Bolt (dado que es un solo owner+agente y el orden lo dicta sobre todo el DAG + el riesgo). Documentar el porqué, no una hoja de cálculo.
- B. Sí, aplicar WSJF con pesos (dime el reparto riesgo/valor/tamaño).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. No aplicar WSJF formal ni asignar puntuaciones numéricas.

Utilizar la heurística walking-skeleton-first + riesgo-primero, documentando para cada Bolt por qué se construye en ese momento, qué dependencia satisface, qué riesgo reduce y qué resultado verificable entrega. Dado que el proyecto tiene un único owner y un agente desarrollador, un modelo numérico de priorización añadiría complejidad sin aportar suficiente valor en esta etapa.

## Q3. Tamaño de un Bolt

- A. **Un Bolt = una unidad de trabajo** (coherente con unit-major: una unidad a la vez, su Definición de Hecho y su checkpoint). El walking skeleton es el hito integrado que atraviesa varias unidades al mínimo, pero el ritmo de construcción sigue siendo por unidad.
- B. Un Bolt agrupa varias unidades relacionadas.
- C. Bolts como cortes finos que cruzan varias unidades.
- D. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Un Bolt corresponde al trabajo de construcción de una unidad.

Mantener la organización unit-major: trabajar una unidad a la vez, con su alcance, Definición de Hecho y checkpoint de revisión. Sin embargo, para cumplir el enfoque walking-skeleton-first, la primera pasada de cada unidad debe implementar únicamente las capacidades mínimas necesarias para habilitar el recorrido vertical integrado. Una vez validado el walking skeleton, se podrán ejecutar pasadas posteriores para completar, robustecer y ampliar las capacidades de cada unidad.

El walking skeleton no será un Bolt independiente ni una nueva unidad; será un hito integrado que se alcanza al completar e integrar los alcances mínimos de las unidades involucradas.

## Q4. ¿Varios Bolts en paralelo o en serie?

- A. **En serie (unit-major)**: a lo sumo un Bolt en vuelo; cada unidad pasa por sus etapas y su checkpoint antes de la siguiente. El DAG documenta qué unidades *podrían* ir en paralelo (informativo para el futuro), pero el ritmo operativo es secuencial.
- B. Permitir varios Bolts en paralelo (requiere cambiar a stage-major + ejecución swarm).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Ejecutar los Bolts en serie, siguiendo el enfoque unit-major.

Mantener como máximo un Bolt en ejecución. Cada unidad debe completar su trabajo y pasar por el checkpoint correspondiente antes de iniciar la siguiente, respetando las dependencias del DAG. El paralelismo que el DAG permita se documentará únicamente como posibilidad arquitectónica futura, sin incorporarlo al modelo operativo actual.

No habilitar ejecución swarm ni construcción stage-major. La secuencia debe ser controlable por un único owner y un agente desarrollador.

## Q5. Dependencias externas que puedan bloquear

¿Hay algo fuera del equipo que nos retrase (APIs, datos, aprobaciones, hand-offs)? Para cada uno: dueño, tiempo, qué Bolt bloquea, plan si se retrasa.

- A. Las externas conocidas son: (1) **proveedor de pasarela** (selección + credenciales + verificación de tarifas con fuentes oficiales) — dueño: owner; bloquea el Bolt de `u6-payments` en su parte de pasarela, **no** el pago manual ni el skeleton; plan si se retrasa: entregar pago manual primero (la pasarela es lo primero que pasaría a Should). (2) **asesoría contable/jurídica** (tarifas tributarias definitivas, retención de comprobantes) — dueño: owner; no bloquea construir, sí operar comercialmente; plan: usar valores configurables marcados "pendiente de validación". (3) **ejecución de `terraform apply`** la hace el owner (el agente no despliega). Sin hand-offs de otros equipos (owner único).
- B. Hay otras dependencias externas que quiero añadir (dímelas).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Mantener las dependencias externas identificadas y gestionarlas de la siguiente manera:

Proveedor de pasarela de pagos: selección del proveedor, revisión de tarifas y condiciones oficiales, obtención de credenciales y validación de la integración. Responsable: owner. Bloquea únicamente la integración de pagos mediante pasarela en u6-payments; no debe bloquear el pago manual ni el walking skeleton. Si se retrasa, se entrega primero el flujo de pago manual y la integración con pasarela se pospone, tratándola como alcance posterior sujeto a priorización.

Asesoría contable y jurídica: validación de reglas tributarias, tarifas aplicables, tratamiento de descuentos, conservación de comprobantes y obligaciones relacionadas con el tratamiento de datos personales. Responsable: owner. No bloquea el desarrollo técnico de las configuraciones, pero sí la definición definitiva de reglas y la operación comercial. Mientras no exista validación, los parámetros deben mantenerse configurables y claramente identificados como pendientes; no asumir que valores provisionales constituyen reglas legales aprobadas.

Despliegue de infraestructura: el agente puede preparar y revisar los cambios de Terraform, pero la ejecución de terraform apply corresponde exclusivamente al owner, previa revisión del plan. Esto puede condicionar la disponibilidad del entorno dev y los checkpoints que requieran infraestructura desplegada. El agente no debe ejecutar despliegues ni asumir que estos se han realizado.

No se identifican hand-offs con otros equipos, dado que el proyecto tiene un único responsable. Si aparece una nueva dependencia externa, deberá registrarse con responsable, impacto, Bolt afectado y alternativa de continuidad.

## Q6. ¿Qué es lo que más te preocupa de esta construcción? (para atacarlo temprano)

- A. Los tres riesgos ya reconocidos, en este orden: **R3 aislamiento multi-tenant** (una sola fuga invalida el MVP), **R1 no sobreventa bajo concurrencia** y **R2 consistencia orden↔pago/idempotencia**. El walking skeleton los ejercita temprano con pruebas en verde como compuerta de salida.
- B. Me preocupa más otra cosa (dímela y la priorizo en la secuencia).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Priorizar los tres riesgos reconocidos en el siguiente orden:

R3 — Aislamiento multi-tenant: una exposición de información entre comercios comprometería la seguridad y la viabilidad del SaaS.

R1 — Prevención de sobreventa: garantizar la consistencia del inventario y las reservas ante solicitudes concurrentes.

R2 — Consistencia orden-pago e idempotencia: evitar pagos duplicados, transiciones inconsistentes, procesamiento repetido de eventos y discrepancias entre el estado de una orden y su pago.

Estos riesgos deben probarse desde el walking skeleton mediante pruebas automatizadas y verificables. R1, R2 y R3 deben permanecer como condiciones obligatorias de salida del hito integrado; no se debe avanzar por el simple hecho de que el flujo visual funcione si las pruebas críticas no están en verde y aprobadas por el owner.

## Q7. Comando de verificación de construcción (greenfield)

Cada unidad terminada se verifica con un comando real del proyecto en su checkpoint. El stack/framework **aún no está elegido** (se decide en diseño técnico), así que todavía no hay un comando ejecutable.

- A. **Diferir la selección del comando** (greenfield): dejar el campo sin fijar; el primer checkpoint de Construcción preguntará por el comando una vez exista el stack y una suite ejecutable. No inventar un placeholder.
- B. Ya sé el comando que quiero usar (dímelo y lo registro).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Diferir la selección del comando de verificación.

El stack tecnológico y el framework todavía no están definidos, por lo que no debe inventarse ni registrarse un comando provisional. La selección se realizará durante el diseño técnico y se confirmará en el primer checkpoint de Construcción, cuando exista una suite de pruebas ejecutable.

Cada unidad deberá contar con verificaciones reales y reproducibles, acordes con su tecnología y alcance. Los comandos y criterios de verificación deberán quedar documentados antes de utilizarse como evidencia de cumplimiento de su Definición de Hecho.

## Q8. Autonomía de los checkpoints de Construcción

Tras validar el walking skeleton (con R1/R2/R3 en verde y tu aprobación), ¿cómo quieres los checkpoints de cada unidad?

- A. **Revisar cada checkpoint (gated)**: me detengo en el checkpoint de cada unidad para tu revisión/aprobación, coherente con cómo venimos trabajando (parada en cada puerta). Las paradas obligatorias (auth, aislamiento, pagos, IAM, antes de `terraform apply`, fallos) se mantienen siempre.
- B. **Continuar automáticamente (autónomo)** tras el skeleton: avanzar unidad a unidad sin detenerme en cada checkpoint ordinario (manteniendo las paradas obligatorias y Plan Approval/confirmaciones).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Revisar cada checkpoint de manera obligatoria (gated).

El agente debe detenerse al finalizar cada unidad y presentar sus resultados, evidencias de verificación, cumplimiento de la Definición de Hecho, riesgos y decisiones pendientes para revisión y aprobación del owner. No debe iniciar automáticamente el siguiente Bolt sin esa aprobación.

Se mantienen además las paradas obligatorias de seguridad, autenticación, aislamiento multi-tenant, pagos, IAM, fallos de pruebas y cualquier operación de infraestructura que requiera intervención del owner, especialmente antes de ejecutar terraform apply.

La aprobación del walking skeleton tampoco elimina la revisión individual de los checkpoints posteriores.

## Assumptions & Open Questions

[assumption] La secuencia de Bolts documenta la prioridad económica y el rationale de construcción, mientras que el DAG define las dependencias técnicas. La planificación no debe alterar ni contradecir la topología aprobada.

[assumption] El walking skeleton es un hito vertical integrado que atraviesa las unidades reales del MVP; no constituye una unidad adicional ni un Bolt independiente.

[assumption] Para materializar el walking skeleton sin abandonar el enfoque unit-major, la primera pasada de cada unidad implementará el alcance mínimo necesario para el flujo integrado. Las capacidades restantes se completarán en pasadas posteriores, con sus respectivos checkpoints.

[assumption] Los Bolts se ejecutan en serie, con un único Bolt en vuelo y aprobación humana al finalizar cada checkpoint.

[assumption] El stack tecnológico, el framework y los comandos de verificación se definirán durante el diseño técnico. No se registrarán comandos ficticios o placeholders.

[assumption] La integración con pasarela de pagos no bloquea el walking skeleton. El pago manual será el mecanismo inicial para validar el recorrido completo.

[assumption] El agente prepara los cambios de infraestructura y las evidencias correspondientes, pero el owner conserva el control de la revisión y ejecución de despliegues.

[assumption] Los parámetros tributarios y de conservación de comprobantes podrán diseñarse como configurables, pero su aplicación comercial queda sujeta a validación contable y jurídica.

[OQ-US-1] El mecanismo de consulta segura de órdenes para compradores invitados permanece abierto. No debe implementarse una consulta anónima basada únicamente en el identificador de la orden. El MVP utilizará consulta autenticada mientras se define y aprueba un mecanismo seguro para invitados.

## Consolidated Summary Confirmation

Resumen del plan de entrega a partir de tus respuestas (Q1–Q8) y asunciones. Confírmalo para generar los artefactos y verificar la frontera Inception→Construcción.

- **Heurística de secuencia (Q1/Q2):** walking-skeleton-first + riesgo-primero, respetando el DAG; rationale documentado por Bolt; sin WSJF numérico.
- **Tamaño y ritmo (Q3/Q4):** un Bolt = una unidad; primera pasada de cada unidad al mínimo para el corte integrado; **unit-major en serie** (un Bolt en vuelo), sin swarm/stage-major; el paralelismo del DAG queda solo como posibilidad futura.
- **Walking skeleton:** hito vertical integrado (no unidad ni Bolt aparte) que atraviesa las unidades mínimas; R1 (no sobreventa), R2 (consistencia orden↔pago/idempotencia) y R3 (aislamiento) con **pruebas en verde** como compuerta de salida y aprobación del owner.
- **Riesgo (Q6):** orden de ataque R3 → R1 → R2; no se avanza solo porque el flujo visual funcione si las pruebas críticas no están verdes y aprobadas.
- **Dependencias externas (Q5):** (1) pasarela — bloquea solo la parte de pasarela de u6, no el pago manual ni el skeleton; si se retrasa, pago manual primero; (2) asesoría contable/jurídica — parámetros configurables marcados "pendiente de validación", no bloquea construir; (3) `terraform apply` lo ejecuta el owner (el agente prepara, no despliega). Sin hand-offs de otros equipos.
- **Ejecución de Construcción:** iteración **unit-major**, ejecución **serial**, checkpoints **enabled**; autonomía **gated** (Q8: revisas cada checkpoint; paradas obligatorias siempre).
- **Comando de verificación (Q7):** **diferido** (greenfield, sin stack aún); el primer checkpoint lo pedirá cuando exista una suite ejecutable. Sin placeholders.
- **Equipo:** un owner + agente desarrollador (AI); los Bolts los ejecuta el `aidlc-developer-agent`.
- **Verificación de frontera:** consolidaré los `traceability.json` de user-stories, domain-design y units-generation en un phase-check Inception con veredicto pass/fail antes de habilitar Construcción.
- OQ-US-1 sigue abierta; el MVP usa consulta de orden solo autenticada.

¿Esto refleja correctamente el plan de entrega que quieres? (`Looks correct` / `Request changes`)

[Answer]:Looks correct
