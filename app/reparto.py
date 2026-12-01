"""Decide qué fotos le tocan a cada índice del Job."""


def elegir_fotos(fotos, indice, total, estrategia="block"):
    """fotos: lista de (ruta, bytes) ordenada por nombre; igual en todos los pods."""
    if estrategia == "block":
        # Bloques contiguos: el índice i se queda con la i-ésima parte de la lista
        n = len(fotos)
        inicio = n * indice // total
        fin = n * (indice + 1) // total
        return fotos[inicio:fin]
    # cyclic y lpt las agrega Roberto
    raise ValueError(f"Estrategia no soportada: {estrategia}")
