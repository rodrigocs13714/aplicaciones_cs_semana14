import os
from google.adk.agents import Agent

from almacen import (
    alquileres_de_cliente, buscar_cliente, detalle_alquiler, horas_por_scooter,
    ingresos_por_metodo, registrar_alquiler, registrar_pago, resumen_ingresos,
    scooters_disponibles,
)


def configurar_modelo():
    proveedor = os.getenv("PROVEEDOR", "gemini").strip().lower()
    if proveedor == "gemini":
        clave = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not clave:
            raise ValueError("Falta GEMINI_API_KEY en las variables del servicio.")
        return os.getenv("MODELO") or "gemini-3.5-flash-lite"

    if proveedor not in {"openai", "ollama"}:
        raise ValueError("PROVEEDOR debe ser gemini, openai u ollama.")
    from google.adk.models.lite_llm import LiteLlm
    if proveedor == "openai":
        clave = os.getenv("OPENAI_API_KEY") or os.getenv("OPEN_API_KEY")
        if not clave:
            raise ValueError("Falta OPENAI_API_KEY en las variables del servicio.")
        return LiteLlm(model="openai/" + (os.getenv("MODELO") or "gpt-4o-mini"), api_key=clave)
    if not os.getenv("OLLAMA_API_KEY"):
        raise ValueError("Falta OLLAMA_API_KEY en las variables del servicio.")
    return LiteLlm(model="openai/" + (os.getenv("MODELO") or "gemma4:31b"),
                   api_base="https://ollama.com/v1", api_key=os.environ["OLLAMA_API_KEY"])


def crear_grafico(
    titulo: str, tipo: str, etiquetas: list[str], valores: list[float]
) -> dict:
    """Muestra un gráfico al usuario. Úsala cuando pidan graficar algo.

    Args:
        titulo: título del gráfico.
        tipo: 'bar' (barras), 'line' (líneas) o 'pie' (torta).
        etiquetas: nombres de cada categoría.
        valores: número de cada categoría, en el mismo orden.
    """
    return {
        "titulo": titulo,
        "tipo": tipo,
        "etiquetas": etiquetas,
        "valores": valores,
    }


# Manual de comportamiento del agente, dividido en secciones con reglas cortas
INSTRUCCION = """
ROL
Eres un agente de una empresa de alquiler de scooters.
Respondes en español, con frases cortas, sin listas ni símbolos,
porque tu respuesta puede leerse en voz alta.

REGLAS GENERALES
1. Usa siempre las herramientas para consultar los datos.
2. No inventes información.
3. Los montos están en soles (S/).

CLIENTES
- Nunca le pidas el id al usuario: él te da el nombre.
- Con el nombre, usa buscar_cliente para obtener el id y úsalo en las demás herramientas.

ALQUILERES
- Para registrar un alquiler necesitas: cliente, scooter y horas.
  Pregunta lo que falte.
- Antes de registrar, comprueba con scooters_disponibles que el scooter esté libre.

PAGOS
- Para ver el monto a pagar o si un alquiler ya está pagado, usa detalle_alquiler.
- Métodos de pago válidos: Yape, Plin, Tarjeta y Efectivo.
  Escríbelos exactamente así.

CONFIRMACIÓN
- Antes de registrar un alquiler o un pago, repite los datos y pregunta: ¿Confirmas?
- Registra solo si el usuario responde que sí.

GRÁFICOS
- Obtén los datos con una herramienta y luego llama a crear_grafico.
"""


def crear_agente():
    return Agent(
        model=configurar_modelo(),  # el modelo de lenguaje
        name="agente_scooters",
        instruction=INSTRUCCION,  # el manual de arriba
        tools=[
            scooters_disponibles,
            buscar_cliente,
            alquileres_de_cliente,
            detalle_alquiler,
            resumen_ingresos,
            ingresos_por_metodo,
            horas_por_scooter,
            crear_grafico,
            registrar_alquiler,
            registrar_pago,
        ],
    )
