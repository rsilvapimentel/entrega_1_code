# Prueba de sistemas
Repositorio para proyecto de prueba de sistemas.

## Introducción

El módulo sobre el que se realizará pruebas unitarias está en [distance](./distance).
Dicho módulo, se subdivide en dos componentes principales:
- El [servicio](./distance/distance_grpc_service.py) que permite recibir objetos [Distance](./distance/helpers.py) para computar distancia entre dos coordenadas.
- El [cliente](./distance/distance_client.py) que simula un cliente (usuario) enviando peticiones al servidor. Estas peticiones envían un conjunto de coordenadas fuente y destino, con las que el servicio computa la distancia entre ambos puntos, retornando la distancia en la unidad solicitada.

Como componente adicional, se agregó un [script de entorno](./distance/env.py) a modo de simplificar la definición de variables generales (tales como el host y el puerto del servidor gRPC).

## Dependencias

Para instalar todas las dependencias requeridas en un entorno aislado, se utilizó [Poetry](https://python-poetry.org/docs/).

Basta con:

1. Instalar [Poetry](https://python-poetry.org/docs/).
2. Clonar el repositorio.
3. Instalar las dependencias ejecutando `poetry install` desde el directorio raíz del repositorio.