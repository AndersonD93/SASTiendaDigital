# Recursos base COMPARTIDOS de plataforma (API Gateway HTTP API, Cognito User Pool,
# AWS Budgets, CloudFront). u1-tenants es la primera unidad del esqueleto y los
# CONSUME; su PROPIEDAD LÓGICA es de la plataforma, no de u1 en exclusiva. Este
# módulo NO los recrea: los recibe por variable (http_api_id, jwt_authorizer_id,
# cognito_user_pool_arn, cloudfront_logo_oac_id, kms_key_arn).
#
# Las unidades siguientes (u2/u7/u8/u9) consumen estos mismos recursos SIN
# duplicarlos; su consolidación definitiva ocurre al construirlas. La alarma de
# presupuesto (AWS Budgets, dev 10 USD/mes al 80%) debe estar ACTIVA antes del
# primer despliegue y es propiedad del módulo de plataforma, no de u1.
#
# Este archivo documenta explícitamente la frontera de propiedad; no declara
# recursos para evitar que u1 cree por accidente infraestructura compartida.
