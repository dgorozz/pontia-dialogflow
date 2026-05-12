from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn
import random
import datetime
from typing import Any


app = FastAPI()

_MONTHS = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


DATA: dict[str, Any] = {
    "appointments": {
        "VET-1234": {"pet_name": "Manuel", "pet_type": "perro", "vet_service": "consulta_general", "date": "2026-05-15T10:00:00+00:00"},
        "VET-5678": {"pet_name": "Santiago", "pet_type": "perro", "vet_service": "vacunacion", "date": "2026-05-20T12:30:00+00:00"}
    },
    "vaccine_history": {
        "Manuel": ["2023-02-10"],
        "Santiago": ["2025-11-15"]
    }
}

def generate_code() -> str:
    while True:
        code = f"VET-{random.randint(1000, 9999)}"
        if code not in DATA["appointments"]:
            return code

def fulfillment(text: str) -> JSONResponse:
    return JSONResponse(content={"fulfillmentText": text})

def string_date_to_human(date_str: str):
    date = datetime.datetime.fromisoformat(date_str)
    day_n = date.day
    month_n = date.month
    month = _MONTHS[month_n-1]
    hour_str = f"{date.hour:02}:{date.minute:02}"
    return f"{day_n} de {month} a las {hour_str}"

@app.post("/webhook")
async def dialogflow_webhook(request: Request):

    req = await request.json()

    query_result = req.get("queryResult", {})
    intent_name = query_result.get("intent", {}).get("displayName", "").strip()
    parameters = query_result.get("parameters", {})

    print(query_result)
    print(intent_name)
    print(parameters)

    session = req.get("session", {})
    print(session)

    if intent_name == "confirm_appointment":
        return create_appointment(query_result)
    elif intent_name == "get_vaccune_state_get_pet_name":
        return get_vaccine_state(parameters)
    elif intent_name == "cancel_appointment_get_code":
        return cancel_appointment(parameters)
    else:
        return JSONResponse(content={"fulfillmentText": "webhook conectado, pero intención no manejada"})


def create_appointment(query_result: dict) -> JSONResponse:

    valid_context = None
    for ctx in query_result.get("outputContexts", []):
        if ctx.get("name", "").endswith("active-appointment"):
            valid_context = ctx
            break

    if not valid_context:
        return fulfillment("Lo siento, no he perdido el hila de la conversación, empecemos de nuevo.")

    params = valid_context.get("parameters")
    pet_name = params.get("pet_name")
    pet_type = params.get("pet_type")
    vet_service = params.get("vet_service")
    date = params.get("date-time", {}).get("date_time", "")

    code = generate_code()

    DATA["appointments"][code] = {
        "pet_name":   pet_name,
        "pet_type":    pet_type,
        "vet_service": vet_service,
        "date":       date,
    }

    response_text = (
        f"¡Cita confirmada! He registrado la cita de {pet_name} "
        f"para {vet_service} el {string_date_to_human(date)}. "
        f"Tu código de cita es {code}. "
        f"¡Guárdalo por si necesitas cancelar o modificarla!"
    )
    return fulfillment(response_text)


def get_vaccine_state(params: dict) -> JSONResponse:
    pet_name = params.get("pet_name")

    if not pet_name:
        return fulfillment("No he podido identificar a tu mascota. ¿Puedes decirme su nombre?")

    history = DATA["vaccine_history"].get(pet_name)

    if history is None:
        return fulfillment(
            f"No tengo registros de vacunas para {pet_name}. "
            f"Si es la primera visita, podemos revisarlo en consulta."
        )

    # Calculamos cuánto hace desde la última vacuna
    try:
        last_date = datetime.datetime.strptime(history[-1], "%Y-%m-%d")
        days_since = (datetime.datetime.now() - last_date).days
        months_since = days_since // 30

        if days_since < 365:
            status = f"está al día (última vacuna hace {months_since} meses, el {last_date.strftime('%d/%m/%Y')})"
        else:
            status = f"podría necesitar una revisión (última vacuna el {last_date.strftime('%d/%m/%Y')}, hace más de un año)"
    except Exception:
        status = f"tiene registradas las siguientes fechas: {', '.join(history)}"

    response_text = (
        f"{pet_name} {status}. "
        f"Tiene un total de {len(history)} vacuna(s) registrada(s). "
        f"¿Quieres pedir cita para una revisión?"
    )
    return fulfillment(response_text)

def cancel_appointment(params: dict) -> JSONResponse:
    code = params.get("appointment_code", "").strip().upper()

    if not code:
        return fulfillment("No he recibido ningún código de cita. ¿Puedes repetirlo? Tiene el formato VET-XXXX.")

    appointment = DATA["appointments"].get(code)

    if appointment is None:
        return fulfillment(
            f"No he encontrado ninguna cita con el código {code}. "
            f"Comprueba que el código es correcto e inténtalo de nuevo."
        )

    pet_name = appointment.get("pet_name")
    date_raw = appointment.get("date")
    
    del DATA["appointments"][code]

    response_text = (
        f"La cita de {pet_name} del {string_date_to_human(date_raw)} ha sido cancelada correctamente. "
        f"Si necesitas pedir otra cita, dímelo cuando quieras."
    )
    return fulfillment(response_text)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
