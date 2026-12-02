"""Decide qué fotos le tocan a cada índice del Job."""


def elegir_fotos(fotos, indice, total, estrategia="block"):
    """fotos: lista de (ruta, bytes) ordenada por nombre; igual en todos los pods."""
    if estrategia == "block":
        # Bloques contiguos: el índice i se queda con la i-ésima parte de la lista
        n = len(fotos)
        inicio = n * indice // total
        fin = n * (indice + 1) // total
        return fotos[inicio:fin]

    if estrategia == "cyclic":
        # Reparto cíclico (round-robin): la foto i va a la tarea i % total
        return [foto for i, foto in enumerate(fotos) if i % total == indice]

    if estrategia == "lpt":
        # Longest Processing Time: ordena de mayor a menor peso en bytes
        # Si empatan en bytes, desempata por ruta ascendente para que sea determinista
        fotos_ordenadas = sorted(fotos, key=lambda item: (-item[1], item[0]))

        # Lleva la suma de bytes acumulados por cada tarea
        bytes_por_tarea = [0] * total
        mis_fotos = []

        for foto in fotos_ordenadas:
            # Busca la tarea con menos bytes; min() elige el índice menor en caso de empate
            tarea_menor = min(range(total), key=lambda t: bytes_por_tarea[t])
            bytes_por_tarea[tarea_menor] += foto[1]

            if tarea_menor == indice:
                mis_fotos.append(foto)

        return mis_fotos

    raise ValueError(f"Estrategia no soportada: {estrategia}")
