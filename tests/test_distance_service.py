import functools
import math
import unittest
from concurrent import futures
from typing import Any, Literal

import grpc

# Stubs/protos del servicio
import distance.distance_unary_pb2 as pb2
import distance.distance_unary_pb2_grpc as pb2_grpc

# Servidor y utilidades del proyecto
from distance.distance_grpc_service import DistanceServicer
from distance.geo_location import Position

SUPPORTED_UNITS = Literal["km", "nm"]
"""Unidades soportadas por el servicio de distancia."""
KM_TO_NM_FACTOR = 0.539956803
"""Factor para convertir de km a nm."""


def estimate_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    unit: SUPPORTED_UNITS = "km",
) -> float:
    """
    Utilidad local para el oráculo mediante Haversine
    (método matemático para calcular la distancia más corta entre dos puntos en la superficie de una esfera).
    Básicamente, calcula la distancia más corta entre dos puntos en la superficie de una esfera
    (app. la forma de la Tierra).

    Args:
        lat1 (float): Latitud 1.
        lon1 (float): Longitud 1.
        lat2 (float): Latitud 2.
        lon2 (float): Longitud 2.
        unit (str): Unidad de medida.
            Por defecto es en kilómetros.

    Returns:
        float

    """
    # Radio Tierra en km
    R = 6371.0
    rlat1, rlon1, rlat2, rlon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = rlat2 - rlat1
    dlon = rlon2 - rlon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    result = R * c
    return result if unit == "km" else result * KM_TO_NM_FACTOR


class DistanceServiceTests(unittest.TestCase):
    """Clase para probar el servicio de distancia."""

    @classmethod
    def setUpClass(cls) -> None:
        """Hook para iniciar un servidor gRPC en memoria (puerto dinámico)."""
        cls.server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
        pb2_grpc.add_DistanceServiceServicer_to_server(DistanceServicer(), cls.server)
        port = cls.server.add_insecure_port("localhost:0")
        cls.server.start()

        cls.addr = f"localhost:{port}"
        cls.channel = grpc.insecure_channel(cls.addr)
        cls.stub = pb2_grpc.DistanceServiceStub(cls.channel)

        # Datos comunes
        cls.src_km_nm = (-33.0351516, -70.5955963)
        cls.dst_km_nm = (-33.0348327, -71.5980458)
        cls.src_same = (10.0, 10.0)
        cls.invalid_unit = (0.0, 0.0), (1.0, 1.0), "millas"

    @classmethod
    def tearDownClass(cls):
        """Hook para apagar servidor gRPC en memoria (puerto dinámico)."""
        cls.channel.close()
        cls.server.stop(grace=None)

    def _request(self, src, dst, unit: str) -> Any:
        """Helper para evitar duplicación en llamadas."""
        return self.stub.geodesic_distance(
            pb2.SourceDest(
                source=pb2.Position(latitude=src[0], longitude=src[1]),
                destination=pb2.Position(latitude=dst[0], longitude=dst[1]),
                unit=unit,
            )
        )

    # ------------------------------------------------------------------------------------
    # SUCCESS PATH: km
    # ------------------------------------------------------------------------------------
    def test_geodesic_km_returns_unit_km(self) -> None:
        """Prueba el retorno en 'km'."""
        resp = self._request(self.src_km_nm, self.dst_km_nm, "km")
        self.assertEqual(resp.unit, "km", "La unidad devuelta debe ser 'km'.")

    def test_geodesic_km_positive_distance(self) -> None:
        """Prueba que la distancia geodésica sea positiva."""
        resp = self._request(self.src_km_nm, self.dst_km_nm, "km")
        self.assertGreater(resp.distance, 0.0, "La distancia debe ser > 0.")

    def test_distance_minus_one(self) -> None:
        """Prueba que la distancia sea negativa."""
        resp = self._request((0.0, 0.0), (1.0, 1.0), "km")
        self.assertEqual(resp.distance, -1.0)

    def test_geodesic_km_matches_haversine(self) -> None:
        """Prueba que la distancia geodésica sea casi igual a la calculada por el helper `_request`."""
        expected_km = estimate_distance(*self.src_km_nm, *self.dst_km_nm)
        resp = self._request(self.src_km_nm, self.dst_km_nm, "km")
        self.assertAlmostEqual(
            resp.distance,
            expected_km,
            delta=1.0,
            msg=f"Distancia esperada ≈{expected_km:.3f} km.",
        )

    # ------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------
    # SUCCESS PATH: nm
    # ------------------------------------------------------------------------------------
    def test_geodesic_nm_returns_unit_nm(self) -> None:
        """Prueba el retorno en 'nm'."""
        resp = self._request(self.src_km_nm, self.dst_km_nm, "nm")
        self.assertEqual(resp.unit, "nm")

    def test_geodesic_nm_matches_haversine_in_nm(self) -> None:
        """Prueba que la distancia geodésica en nm sea casi igual a la distancia calculada con el helper `_request`."""
        expected_km = estimate_distance(*self.src_km_nm, *self.dst_km_nm)
        expected_nm = expected_km * KM_TO_NM_FACTOR  # km -> millas náuticas
        resp = self._request(self.src_km_nm, self.dst_km_nm, "nm")
        self.assertAlmostEqual(
            resp.distance,
            expected_nm,
            delta=1.0,
            msg=f"Distancia esperada ≈{expected_nm:.3f} nm.",
        )

    # ------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------
    # SUCCESS PATH: ZERO DISTANCE
    # ------------------------------------------------------------------------------------
    def test_zero_distance_value_zero(self) -> None:
        """Prueba que la distancia entre dos coordenadas idénticas sea igual a 0."""
        resp = self._request(self.src_same, self.src_same, "km")
        self.assertAlmostEqual(resp.distance, 0.0, msg="Distancia debe ser ~0.")

    # ------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------
    # DEFAULT UNIT: "" -> km
    # ------------------------------------------------------------------------------------
    def test_default_unit_blank_returns_km(self) -> None:
        """Prueba que al no proporcionar la unidad de medida, por defecto retorne 'km'."""
        resp = self._request(self.src_km_nm, self.dst_km_nm, "")
        self.assertEqual(resp.unit, "km", "Unidad por defecto debe ser 'km'.")

    def test_default_unit_blank_matches_haversine(self) -> None:
        """Prueba que al no propocionar la unidad, el helper `_request` retorne un valor igual al servicio."""
        expected_km = estimate_distance(*self.src_km_nm, *self.dst_km_nm)
        resp = self._request(self.src_km_nm, self.dst_km_nm, "")
        self.assertAlmostEqual(resp.distance, expected_km)

    # ------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------
    # INVALID UNIT -> distance=-1.0, unit='invalid'
    # ------------------------------------------------------------------------------------
    def test_invalid_unit_sets_unit_invalid(self) -> None:
        """Prueba que se arroje una excepción de ValueError al dar una unidad de medida no soportada."""
        call = functools.partial(self._request, *self.__class__.invalid_unit)
        self.assertRaises(ValueError, call)

    # ------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------
    # EXCEPCIONES en el modelo de dominio
    # ------------------------------------------------------------------------------------
    def test_position_raises_on_out_of_range_latitude(self) -> None:
        """Prueba que al tener una latitud mayor a 90, haya una excepción de ValueError."""
        with self.assertRaises(
            ValueError,
            msg="Latitud > 90 debe lanzar ValueError.",
        ):
            Position(91.0, 0.0, 0.0)

    def test_position_raises_on_out_of_range_longitude(self) -> None:
        """Prueba que al tener una longitud mayor a 180, haya una excepción de ValueError."""
        with self.assertRaises(
            ValueError,
            msg="Longitud > 180 debe lanzar ValueError.",
        ):
            Position(0.0, 181.0, 0.0)

    # ------------------------------------------------------------------------------------
