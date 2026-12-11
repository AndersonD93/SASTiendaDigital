# Decisiones de tech-stack — u1-tenants (transversales a las 9 unidades backend)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants`.
> Estas decisiones se toman en la primera unidad y son **transversales** al backend de las 9 unidades (se registrarán en `project.md ## Tech Stack`). El frontend (u8-storefront, u9-frontend) elige su tecnología de presentación de forma independiente.
> Fuente: respuestas Q1, Q2, Q10 de `nfr-requirements-questions.md`; restricciones C1–C4 y `team-practices`.

## TS1 — Runtime backend: Python (Q1=B)

- **Decisión:** las funciones Lambda del backend de las 9 unidades se implementan en **Python**, en una versión soportada por AWS Lambda y **fijada durante el diseño técnico** (no se fija un número aquí como hecho; candidatas actuales soportadas por Lambda, p. ej. 3.12/3.13, a confirmar contra el soporte vigente de AWS antes de implementar).
- **Rationale:** sintaxis concisa, `boto3` maduro para los servicios AWS, buen ajuste para handlers serverless; el equipo prioriza consistencia de desarrollo/validación/pruebas/mantenimiento en Python para todas las unidades.
- **Disciplina de tipos:** se usan **type hints** y validación explícita en los límites de confianza (no se delega la corrección al tipado dinámico). El uso de Python **no elimina** la obligación de validar entradas, contratos y transiciones de estado en tiempo de ejecución.
- **Alcance:** aplica al backend. **No** obliga a Python en el frontend: u8/u9 definen su stack de UI por separado.
- **Registro:** la versión definitiva de Python y sus dependencias se registran en `project.md ## Tech Stack` al promover las prácticas.

## TS2 — Exposición y validación en el límite (Q2=A)

- **Decisión:** Lambdas detrás de **API Gateway** (la elección entre **HTTP API** y **REST API** se decide en diseño técnico según autenticación, integración, observabilidad y costo). **Handlers delgados**: recibir la solicitud → validar contexto y datos de entrada → invocar el caso de uso → transformar el resultado en respuesta consistente.
- **Validación:** **Pydantic** para validar y estructurar las entradas en el límite de confianza, convirtiéndolas a tipo de dominio una sola vez; alimenta el **envelope de error uniforme** del proyecto. Pydantic valida forma/tipos; **no sustituye** las validaciones de negocio, de transición de estado ni de autorización.
- **Sin framework web pesado** dentro de la Lambda en el MVP.

## TS3 — Stack de calidad y seguridad (Q10=A)

- **Pruebas:** **pytest** como framework principal.
- **Cobertura:** **pytest-cov**, umbral mínimo **80% de línea** en CI (piso del scope `feature`) + **cobertura de ramas reforzada** en la lógica crítica (en u1-tenants: máquina de estados de activación, reserva de subdominio, resolución tributaria, resolución de `tenantId`).
- **Validación de datos:** **Pydantic** (coherente con TS2).
- **Lint y formato:** **Ruff** (lint + formato Python) con reglas de seguridad (familia `S`); su fallo bloquea el merge, igual que el estilo (shift-left).
- **Seguridad del código y dependencias:** análisis estático y revisión de dependencias compatibles con Python, **seleccionados y verificados en diseño técnico**; escaneo de **secretos** (pre-commit + CI) y de **dependencias/IaC (Terraform)** en CI (ya mandatos del proyecto).
- **Integración con DynamoDB:** **DynamoDB Local** como alternativa por defecto para pruebas locales de integración; **LocalStack NO es dependencia obligatoria** del MVP y su adopción requiere verificar licencia/costo/beneficio antes.
- **Nota de rigor:** las herramientas concretas, versiones y comandos ejecutables se documentan al cerrar el stack técnico. **No se inventan comandos** ni se declara una verificación como exitosa sin haberla ejecutado.

## Restricciones de plataforma que enmarcan el stack (contexto, no re-decididas aquí)

- AWS serverless (Lambda, API Gateway, DynamoDB, Cognito, S3, CloudFront, EventBridge, Step Functions donde aplique), región `us-east-1` (C1).
- IaC con **Terraform**; el agente solo corre `fmt`/`validate`, nunca `apply`/`destroy` (C2, prohibición de proyecto).
- Monorepo `modules/<unidad>/` (C3); specs OpenAPI versionadas como contrato.
- Secretos en **Secrets Manager/SSM**, nunca en el repo (C4, prohibición de proyecto).

## Pendientes / Open Questions

- Versión exacta de Python soportada por Lambda — a fijar en diseño técnico contra el soporte vigente de AWS.
- Elección API Gateway HTTP API vs. REST API — diseño técnico.
- Herramienta concreta de SAST/escaneo de dependencias para Python — diseño técnico.
- Modelo físico DynamoDB (OQ2) — data-modelling / Infrastructure Design.
