from datetime import date, datetime
from decimal import Decimal

from monee.dominio.modelos import Movimiento, Tipo
from monee.dominio.tiempo import LIMA
from monee.servicios.clasificacion import Clasificador
from monee.servicios.presupuesto import Limites, Presupuesto
from monee.servicios.tarjetas import Tarjetas
from monee.servicios.tendencias import por_mes, por_semana

HOY = date(2027, 2, 10)  # miércoles


def gastar(almacen, dia, monto, categoria=None, tipo=Tipo.GASTO):
    n = almacen.conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]
    fecha = datetime(dia.year, dia.month, dia.day, 8, n, tzinfo=LIMA)
    movimiento = Movimiento(tipo, Decimal(monto), "PEN", fecha, f"TIENDA {n}", "bcp", str(n))
    with almacen.conexion:
        id_movimiento = almacen._insertar(movimiento, None)
    if categoria:
        Clasificador(almacen).clasificar(id_movimiento, categoria)
    return id_movimiento


def totales(serie):
    return [p.gasto.total_centimos for p in serie.periodos]


def test_empieza_en_el_primer_mes_con_gastos(almacen):
    gastar(almacen, date(2026, 11, 5), "10.00", categoria=1)
    gastar(almacen, date(2027, 1, 10), "20.00", categoria=1)
    gastar(almacen, date(2027, 1, 11), "40.00", categoria=2)
    gastar(almacen, HOY, "5.00")

    serie = por_mes(almacen, HOY)
    assert [f"{p.desde:%Y-%m}" for p in serie.periodos] == ["2026-11", "2026-12", "2027-01", "2027-02"]
    assert totales(serie) == [1000, 0, 6000, 500]
    assert serie.periodos[2].gasto.categorias == {1: 2000, 2: 4000}
    assert serie.periodos[3].gasto.categorias == {}  # está por revisar
    # Al 10 de enero solo se había hecho la primera compra.
    assert (serie.antes.total_centimos, serie.antes.categorias) == (2000, {1: 2000})


def test_el_ultimo_dia_se_compara_con_todo_el_mes_anterior(almacen):
    gastar(almacen, date(2027, 1, 31), "30.00")
    assert por_mes(almacen, date(2027, 2, 27)).antes.total_centimos == 0
    assert por_mes(almacen, date(2027, 2, 28)).antes.total_centimos == 3000


def test_las_cuotas_cuentan_en_cada_mes_y_una_vez_por_semana(almacen):
    compra = gastar(almacen, date(2026, 12, 30), "90.00")
    Tarjetas(almacen).fijar_cuotas(compra, 3)
    assert totales(por_mes(almacen, HOY)) == [3000, 3000, 3000]
    assert por_mes(almacen, HOY).antes.total_centimos == 3000
    assert totales(por_semana(almacen, HOY)) == [3000, 0, 0, 0, 0, 0, 0]


def test_semanas_de_lunes_a_domingo(almacen):
    gastar(almacen, date(2027, 1, 31), "1.00")  # domingo
    gastar(almacen, date(2027, 2, 3), "2.00")
    gastar(almacen, date(2027, 2, 4), "4.00")  # jueves: después de esta altura
    gastar(almacen, date(2027, 2, 8), "8.00")
    gastar(almacen, HOY, "3.00", tipo=Tipo.DEVOLUCION)

    serie = por_semana(almacen, HOY)
    assert totales(serie) == [100, 600, 500]
    assert (serie.periodos[-1].desde, serie.periodos[-1].hasta) == (date(2027, 2, 8), date(2027, 2, 14))
    assert serie.antes.total_centimos == 200


def test_cada_mes_lleva_el_limite_que_tenia(almacen):
    gastar(almacen, date(2026, 12, 5), "10.00")
    Presupuesto(almacen).guardar(Limites(50000, {1: 20000}), "2027-01")
    Presupuesto(almacen).guardar(Limites(60000, {}), "2027-02")
    periodos = por_mes(almacen, HOY).periodos
    assert [p.limite_centimos for p in periodos] == [None, 50000, 60000]
    assert [p.limites for p in periodos] == [{}, {1: 20000}, {}]


def test_api_sin_gastos(api):
    r = api.get("/api/tendencias").json()
    for serie in (r["meses"], r["semanas"]):
        assert len(serie["periodos"]) == 1
        assert serie["periodos"][0]["gasto"] == {"total_centimos": 0, "categorias": {}}
        assert serie["antes"] is None
