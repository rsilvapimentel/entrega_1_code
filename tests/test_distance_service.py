import math
import unittest
from concurrent import futures

import grpc

# Stubs/protos del servicio
import distance.distance_unary_pb2 as pb2
import distance.distance_unary_pb2_grpc as pb2_grpc

# Servidor y utilidades del proyecto
from distance.distance_grpc_service import DistanceServicer
from distance.geo_location import Position


# ---- Utilidad local para el oráculo: Haversine en KM ----
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0  # radio Tierra en km
    rlat1, rlon1, rlat2, rlon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = rlat2 - rlat1
    dlon = rlon2 - rlon1
    a = math.sin(dlat/2)**2 + math.cos(rlat1)*math.cos(rlat2)*math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


class DistanceServiceTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Inicia un servidor gRPC en memoria (puerto dinámico)
        cls.server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
        pb2_grpc.add_DistanceServiceServicer_to_server(DistanceServicer(), cls.server)
        port = cls.server.add_insecure_port("localhost:0")
        cls.server.start()

        cls.addr = f"localhost:{port}"
        cls.channel = grpc.insecure_channel(cls.addr)
        cls.stub = pb2_grpc.DistanceServiceStub(cls.channel)

    @classmethod
    def tearDownClass(cls):
        cls.channel.close()
        cls.server.stop(grace=None)

    # ---- SUCCESS PATH: km ----
    def test_geodesic_km_success(self):
        src = (-33.0351516, -70.5955963)
        dst = (-33.0348327, -71.5980458)

        expected_km = haversine_km(*src, *dst)

        resp = self.stub.geodesic_distance(pb2.SourceDest(
            source=pb2.Position(latitude=src[0], longitude=src[1]),
            destination=pb2.Position(latitude=dst[0], longitude=dst[1]),
            unit="km"
        ))
        self.assertEqual(resp.unit, "km", "La unidad devuelta debe ser 'km'")
        self.assertGreater(resp.distance, 0.0, "La distancia debe ser > 0")
        # Tolerancia prudente entre Haversine y método del servicio
        self.assertAlmostEqual(resp.distance, expected_km, delta=1.0,
                               msg=f"Distancia esperada ≈{expected_km:.3f} km")

    # ---- SUCCESS PATH: nm ----
    def test_geodesic_nm_success(self):
        src = (-33.0351516, -70.5955963)
        dst = (-33.0348327, -71.5980458)
        expected_km = haversine_km(*src, *dst)
        expected_nm = expected_km * 0.539956803  # km -> millas náuticas

        resp = self.stub.geodesic_distance(pb2.SourceDest(
            source=pb2.Position(latitude=src[0], longitude=src[1]),
            destination=pb2.Position(latitude=dst[0], longitude=dst[1]),
            unit="nm"
        ))
        self.assertEqual(resp.unit, "nm")
        self.assertAlmostEqual(resp.distance, expected_nm, delta=1.0,
                               msg=f"Distancia esperada ≈{expected_nm:.3f} nm")

    # ---- SUCCESS PATH: ZERO DISTANCE ----
    def test_zero_distance_same_point(self):
        src = (10.0, 10.0)
        resp = self.stub.geodesic_distance(pb2.SourceDest(
            source=pb2.Position(latitude=src[0], longitude=src[1]),
            destination=pb2.Position(latitude=src[0], longitude=src[1]),
            unit="km"
        ))
        self.assertEqual(resp.unit, "km")
        self.assertAlmostEqual(resp.distance, 0.0, delta=0.001, msg="Distancia debe ser ~0")

    # ---- DEFAULT UNIT: "" -> km ----
    def test_default_unit_blank_should_be_km(self):
        src = (-33.0351516, -70.5955963)
        dst = (-33.0348327, -71.5980458)
        expected_km = haversine_km(*src, *dst)

        resp = self.stub.geodesic_distance(pb2.SourceDest(
            source=pb2.Position(latitude=src[0], longitude=src[1]),
            destination=pb2.Position(latitude=dst[0], longitude=dst[1]),
            unit=""  # vacío
        ))
        self.assertEqual(resp.unit, "km", "Unidad por defecto debe ser 'km'")
        self.assertAlmostEqual(resp.distance, expected_km, delta=1.0)

    # ---- INVALID UNIT -> distance=-1.0, unit='invalid' (según especificación) ----
    def test_invalid_unit_returns_invalid(self):
        src = (0.0, 0.0)
        dst = (1.0, 1.0)
        resp = self.stub.geodesic_distance(pb2.SourceDest(
            source=pb2.Position(latitude=src[0], longitude=src[1]),
            destination=pb2.Position(latitude=dst[0], longitude=dst[1]),
            unit="millas"  # no soportada
        ))
        self.assertEqual(resp.unit, "invalid")
        self.assertEqual(resp.distance, -1.0)

    # ---- EXCEPCIONES en el modelo de dominio (valores fuera de rango) ----
    def test_position_raises_on_out_of_range_lat(self):
        with self.assertRaises(ValueError, msg="Latitud > 90 debe lanzar ValueError"):
            Position(91.0, 0.0, 0.0)

    def test_position_raises_on_out_of_range_lon(self):
        with self.assertRaises(ValueError, msg="Longitud > 180 debe lanzar ValueError"):
            Position(0.0, 181.0, 0.0)
