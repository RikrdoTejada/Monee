# Cómo calcula Monee

## Clasificar gastos

Los comercios conocidos reciben su categoría solos. El resto queda por revisar, igual que los
pagos a personas, que pueden ir a una categoría distinta cada vez. Un cobro con tarjeta a nombre de
alguien también se pregunta siempre, y no aparece entre los comercios de Inicio. Se clasifican en la app o desde la terminal:

```powershell
$env:MONEE_TITULAR = "Tu Nombre Completo"
python -m monee.revisar
```

En el servidor: `docker compose exec worker python -m monee.revisar`. Monee recuerda cada
respuesta: en un comercio la aplica la próxima vez y en una persona la usa como sugerencia.

En Por revisar puedes indicar también la descripción y las cuotas; todo se guarda junto. Las
categorías que no caben en tres filas están en el menú **Otras categorías**.

Para cambiar las categorías, entra a Tendencias y toca **Editar**. Cada una muestra sus comercios:

- Los que aprendió de tus respuestas comparan el nombre completo. Los que agregas tú se aplican a
  todo comercio que contenga ese texto. Si coinciden los dos, gana el aprendido.
- Mover u olvidar un comercio solo afecta a los próximos gastos.
- Al borrar una categoría eliges cuál recibe sus gastos y comercios. Su límite se pierde.

## Tarjetas de crédito

Para cada tarjeta indicas la línea, los días de cierre y pago, y la deuda que muestra hoy el
banco. Desde ahí Monee suma las compras y resta los pagos. Si se desvía, vuelve a guardar la
tarjeta con la deuda correcta.

- **iO:** los pagos y el estado de cuenta se leen del correo. Para leer también las compras del
  PDF, define `MONEE_CLAVE_IO` con tu DNI antes de iniciar el worker. Las que ya llegaron por
  correo no se repiten. El PDF solo da el día, así que esas compras no muestran la hora.
- **BCP:** lo que toca pagar es un estimado y el pago se registra a mano, hasta tener ejemplos
  de esos correos.
- Una compra en cuotas ocupa la línea completa y se cobra por partes desde el primer cierre.
  En el presupuesto, cada cuota cuenta en su mes, empezando por el de la compra.

## Presupuesto

Puedes poner un límite para todo el mes y otro por categoría. Se repiten cada mes; si los cambias,
rigen desde el mes en curso y los anteriores conservan los suyos. Lo que falta revisar ya cuenta en
el total, pero no en una categoría.

Inicio avisa cuando ya usaste el 80% de un límite. También recuerda enviar el reporte de Yape si el
último llegó hace 7 días o más.

## Tendencias

Muestra los últimos 6 meses u 8 semanas, desde la primera con gastos. El periodo en curso se compara
con lo que llevabas en el anterior a la misma altura, no con el periodo completo. Por mes, cada
cuota cuenta en el suyo; por semana, solo la primera, el día de la compra.

## Dólares

El monto original se conserva y el monto en soles se calcula con el tipo de cambio de venta
de la SBS que publica el [BCRP](https://estadisticas.bcrp.gob.pe/estadisticas/series/ayuda/api).
Los fines de semana y feriados se usa el último publicado. Tu banco aplica su propio tipo de
cambio, así que puede haber una pequeña diferencia con tu estado de cuenta.
