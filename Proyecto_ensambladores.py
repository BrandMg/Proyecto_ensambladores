import os
import re
from tkinter import Tk, filedialog, Text, Button, Label, Scrollbar, END, Frame, messagebox, Toplevel
from tkinter.font import Font


# DEFINICIONES DE TOKENS
# ================================================================

INSTRUCCIONES_ASIGNADAS = {
    'CLD', 'CLI', 'MOVSB', 'MOVSW', 'XLATB', 'AAA', 'POP', 'IDIV', 'PUSH', 'DEC', 'ROR', 'SUB', 'XOR', 'AND',
    'JAE', 'JCXZ', 'JL', 'JNGE', 'JNP', 'JP', 'MOV', 'ADD', 'INC', 'JMP', 'JE', 'JNE', 'CALL', 'RET', 'CMP'
}

SEUDOINSTRUCCIONES = {
    '.DATA', '.CODE', '.STACK', 'SEGMENT', 'ENDS', 'ASSUME', ".CODE SEGMENT", ".DATA SEGMENT", ".STACK SEGMENT", "BYTE PTR", "WORD PTR",
    'DB', 'DW', 'DD', 'DUP', 'EQU', 'ORG', 'END', 'OFFSET', 'PTR', 'LABEL', 'PROC', 'ENDP', 'MACRO', 'ENDM', '.MODEL', 'PUBLIC', 'EXTRN'
}

REGISTROS_8086 = {
    'AX', 'BX', 'CX', 'DX', 'SP', 'BP', 'SI', 'DI', 'AL', 'AH', 'BL', 'BH', 'CL', 'CH', 'DL', 'DH',
    'CS', 'DS', 'ES', 'SS', 'IP', 'FLAGS'
}

# LIMPIEZA Y SEPARACION DE CODIGO
# ================================================================

def limpiar_y_separar_codigo(contenido_fuente):
    lineas_limpias = []
    for linea in contenido_fuente.splitlines():
        indice_comentario = linea.find(';')
        if indice_comentario != -1:
            linea_sin_comentario = linea[:indice_comentario]
        else:
            linea_sin_comentario = linea
        lineas_limpias.append(linea_sin_comentario.strip())

    codigo_sin_comentarios = '\n'.join(lineas_limpias)
    codigo_normalizado = re.sub(r'([\[\],:])', r' \1 ', codigo_sin_comentarios)

    # EXPRESIONES QUE SE MANTIENEN COMO UN SOLO ELEMENTO
    patron = r'''
        \.code\s+segment |           
        \.data\s+segment |           
        \.stack\s+segment |          
        byte\s+ptr |                 
        word\s+ptr |                 
        dup\s*\([^)]*\) |            
        \[[^\]]*\] |                 
        "(?:[^"\\]|\\.)*" |          
        '(?:[^'\\]|\\.)*' |          
        [^\s]+                       
    '''

    elementos_separados = re.findall(patron, codigo_normalizado, flags=re.IGNORECASE | re.VERBOSE)
    elementos_separados = [e.strip() for e in elementos_separados if e.strip()]
    elementos_separados = [e for e in elementos_separados if e not in {',', ':'}]
    return elementos_separados

# CLASIFICACION DE ELEMENTOS
# ================================================================

def clasificar_elemento(token):
    token = token.strip()
    if not token:
        return "VACÍO"

    token_upper = token.upper()

    # Detectar DUP(...) 
    if re.fullmatch(r'(?i)dup\s*\(.*\)', token):
        return "SEUDOINSTRUCCION"

    # Detectar referencias  [ ... ]
    if re.fullmatch(r'\[.*\]', token):
        return "PSEUDOINSTRUCCION"  

    # Detectar seudoinstrucciones 
    if token_upper in SEUDOINSTRUCCIONES:
        return "SEUDOINSTRUCCION"

    # Normalizar el token para análisis base
    base_match = re.match(r'[A-Za-z]+', token)
    base_token = base_match.group().upper() if base_match else token_upper

    # Instrucciones 
    if base_token in INSTRUCCIONES_ASIGNADAS:
        return "INSTRUCCION ASIGNADA"

    # Registros
    if token_upper in REGISTROS_8086:
        return "REGISTRO"

    # Seudoinstrucciones 
    if base_token in SEUDOINSTRUCCIONES:
        return "SEUDOINSTRUCCION"

    # Constantes Hexadecimales
    if token.endswith(('H', 'h')):
        valor = token[:-1]
        if re.fullmatch(r'[0-9A-Fa-f]+', valor):
            return "CONSTANTE HEXADECIMAL"
        else:
            return "SIMBOLO"

    # Constantes binarias 
    if token.endswith(('B', 'b')):
        valor = token[:-1].replace('_', '')  
        if re.fullmatch(r'[01]+', valor) and len(valor) in {8, 16}:
            return "CONSTANTE BINARIA"
        elif re.fullmatch(r'[01]+', valor):
            return "SIMBOLO"
        else:
            return "SIMBOLO"

    # Constante decimal pura
    if re.fullmatch(r'[0-9]+', token):
        return "CONSTANTE DECIMAL"

    # Constantes de carácter
    if (token.startswith("'") and token.endswith("'")):
        contenido = token[1:-1]
        if 1 <= len(contenido) <= 2:
            return "CONSTANTE DE CARACTER"
        else:
            return "CADENA"

    # Cadenas entre comillas 
    if re.fullmatch(r'".*"|\'.*\'', token):
        return "CADENA"

    # Símbolos / identificadores:
    if re.fullmatch(r'[A-Za-z_@.$?][A-Za-z0-9_@.$?]*', token) or re.fullmatch(r'[0-9][A-Za-z0-9_@.$?]+', token):
        return "SIMBOLO"

    # Casos con números seguidos de letras 
    if re.fullmatch(r'[0-9]+[A-Za-z]+', token):
        return "SIMBOLO"

    # Si nada aplica, no identificado
    return "ELEMENTO NO IDENTIFICADO"

# NUEVAS FUNCIONES PARA FASE 2
# ------------------------------------------------------------

def obtener_lineas_limpias(contenido_fuente):
    lineas = contenido_fuente.splitlines()
    resultado = []
    for i, linea in enumerate(lineas, start=1):
        orig = linea.rstrip('\n')
        idx = orig.find(';')
        if idx != -1:
            limpia = orig[:idx]
        else:
            limpia = orig
        limpia = limpia.strip()
        resultado.append((i, orig, limpia))
    return resultado

# Utilidades para tamaño de operandos

REGISTROS_BYTE = {'AL','AH','BL','BH','CL','CH','DL','DH'}
REGISTROS_PALABRA = {'AX','BX','CX','DX','SP','BP','SI','DI'}
REGISTROS_SEGMENTO = {'CS','DS','ES','SS'}
# tamaño en bytes
def tam_registro(reg):
    r = reg.upper()
    if r in REGISTROS_BYTE:
        return 1
    if r in REGISTROS_PALABRA:
        return 2
    if r in REGISTROS_SEGMENTO:
        return 2
    return None

# Estima tamaño en bytes para constantes numéricas simples (decimal, hex con H...).
def tam_constante(token):
    if token.startswith("'") and token.endswith("'"):
        contenido = token[1:-1]
        return len(contenido)  
    token_u = token.upper()

    if token_u.endswith('H'):
        try:
            val = int(token_u[:-1], 16)
            return 1 if val <= 0xFF else 2
        except:
            return None

    if token_u.endswith('B') and re.fullmatch(r'[01]+', token_u[:-1]):
        val = int(token_u[:-1], 2)
        return 1 if val <= 0xFF else 2

    if re.fullmatch(r'\d+', token_u):
        try:
            val = int(token_u)
            return 1 if val <= 0xFF else 2
        except:
            return None
    return None

# Clase analizador sintáctico y semántico
class AnalizadorSintactico:
    def __init__(self, contenido_fuente):
        self.contenido_fuente = contenido_fuente
        self.lineas = obtener_lineas_limpias(contenido_fuente)
        self.segmento_actual = None
        self.resultados = []  
        self.tabla_simbolos = []  
        self.offset_datos = 0
        self.pila_definida = False
        self.etiquetas_definidas = {}  
        self.direccion_instr = 0  
        self.errores = []
        self.simbolos_definidos = {}  
        self.cuenta_operandos = {
            'PUSH': (1,1), 'POP': (1,1), 'INC': (1,1), 'DEC': (1,1), 'CLC': (0,0),
            'CLD': (0,0), 'CLI': (0,0), 'AAA': (0,0), 'RET': (0,0),
            'MOV': (2,2), 'ADD': (2,2), 'SUB': (2,2), 'XOR': (2,2), 'AND': (2,2),
            'ROR': (1,2), 'IDIV': (1,1), 'CMP': (2,2),
            'JMP': (1,1),'JE':(1,1),'JNE':(1,1),'JAE':(1,1),'JL':(1,1),'JCXZ':(1,1),'CALL':(1,1)
        }

    def agregar_simbolo(self, nombre, tipo, segmento, tamano, direccion):
        self.tabla_simbolos.append({
            'name': nombre,
            'type': tipo,
            'segment': segmento,
            'size': tamano,
            'addr': f"{direccion:04X}"
        })
        self.simbolos_definidos[nombre.upper()] = {
            'type': tipo,
            'segment': segmento,
            'size': tamano,
            'addr': direccion
        }

# Hace un barrido por líneas y valida .stack, .data y .code.
    def analizar(self):
        idx = 0
        total = len(self.lineas)
        while idx < total:
            lineno, orig, clean = self.lineas[idx]
            if not clean:
                self.resultados.append((lineno, orig, True, "Línea vacía"))
                idx += 1
                continue

            tok_upper = clean.strip().upper()

            if re.match(r'(?i)\.STACK\b', tok_upper):
                idx = self._procesar_stack(idx)
                continue
            elif re.match(r'(?i)\.DATA\b', tok_upper):
                idx = self._procesar_data(idx)
                continue
            elif re.match(r'(?i)\.CODE\b', tok_upper):
                idx = self._procesar_code(idx)
                continue
            else:
                self.resultados.append((lineno, orig, False, "Fuera de segmento o directiva desconocida"))
                idx += 1
        return self.resultados, self.tabla_simbolos


    def _procesar_stack(self, index):
        lineno, orig, clean = self.lineas[index]
        self.resultados.append((lineno, orig, True, "Inicio de segmento STACK"))
        index += 1
        encontrado_dw = False
        while index < len(self.lineas):
            ln, o, cl = self.lineas[index]
            if not cl:
                self.resultados.append((ln, o, True, "Línea vacía dentro de STACK"))
                index += 1
                continue
            if re.match(r'(?i)ends\b', cl):
                if not encontrado_dw:
                    self.resultados.append((ln, o, False, "STACK no contiene declaración dw válida"))
                else:
                    self.resultados.append((ln, o, True, "Fin de segmento STACK"))
                return index + 1
            m = re.match(r'(?i)\s*dw\s+([0-9A-Fa-fhHbB]+)\s+dup\s*\(\s*([0-9A-Fa-fhHbB\'"]+)\s*\)\s*$', cl)
            if m:
                encontrado_dw = True
                num = m.group(1)
                dupval = m.group(2)
                num_bytes = tam_constante(str(num)) or 2
                try:
                    if str(num).upper().endswith('H'):
                        n = int(str(num)[:-1], 16)
                    else:
                        n = int(str(num))
                except:
                    n = None
                try:
                    if isinstance(dupval, str) and dupval.startswith("'") and dupval.endswith("'"):
                        size_of_dup = len(dupval[1:-1])
                    else:
                        if str(dupval).upper().endswith('H'):
                            size_of_dup = 1 if int(str(dupval)[:-1], 16) <= 0xFF else 2
                        elif str(dupval).upper().endswith('B') and re.fullmatch(r'[01]+', str(dupval)[:-1]):
                            size_of_dup = 1 if int(str(dupval)[:-1], 2) <= 0xFF else 2
                        else:
                            size_of_dup = 1 if int(dupval) <= 0xFF else 2
                except:
                    size_of_dup = 1
                self.agregar_simbolo('STACK', 'stack', 'STACK', size_of_dup * (n if n else 1), 0)
                self.resultados.append((ln, o, True, "Declaración dw ... dup(...) válida en STACK"))
            else:
                self.resultados.append((ln, o, False, "Sintaxis inválida en STACK; se esperaba 'dw N dup(M)'"))
            index += 1
        self.resultados.append((lineno, orig, False, "Falta 'ends' para cerrar .stack"))
        return index

    def _procesar_data(self, index):
        lineno, orig, clean = self.lineas[index]
        self.resultados.append((lineno, orig, True, "Inicio de segmento DATA"))
        index += 1
        while index < len(self.lineas):
            ln, o, cl = self.lineas[index]
            if not cl:
                self.resultados.append((ln, o, True, "Línea vacía dentro de DATA"))
                index += 1
                continue
            if re.match(r'(?i)ends\b', cl):
                self.resultados.append((ln, o, True, "Fin de segmento DATA"))
                return index + 1

            m_equ = re.match(r'^\s*([A-Za-z_@.$?][A-Za-z0-9_@.$?]*)\s+equ\s+(.+)$', cl, flags=re.IGNORECASE)
            m_db_dw = re.match(r'^\s*([A-Za-z_@.$?][A-Za-z0-9_@.$?]*)\s+(db|dw)\s+(.+)$', cl, flags=re.IGNORECASE)
            if m_equ:
                nombre = m_equ.group(1)
                val = m_equ.group(2).strip()
                tam = tam_constante(val) or 2
                addr = self.offset_datos
                self.agregar_simbolo(nombre, 'equ', 'DATA', tam, addr)
                self.resultados.append((ln, o, True, "EQU válida"))
            elif m_db_dw:
                nombre = m_db_dw.group(1)
                directiva = m_db_dw.group(2).lower()
                operando = m_db_dw.group(3).strip()
                m_dup = re.match(r'^\s*([0-9]+)\s+dup\s*\(\s*(.+)\s*\)\s*$', operando, flags=re.IGNORECASE)
                if m_dup:
                    cantidad = int(m_dup.group(1))
                    interno = m_dup.group(2).strip()
                    if directiva == 'db':
                        if interno.startswith("'") and interno.endswith("'"):
                            tam_unidad = len(interno[1:-1])
                            tam_total = tam_unidad * cantidad
                            self.agregar_simbolo(nombre, 'db_dup_char', 'DATA', tam_total, self.offset_datos)
                            self.resultados.append((ln, o, True, f"Declaración db ... dup(...) válida ({cantidad} x char)"))
                            self.offset_datos += tam_total
                        else:
                            unidad = tam_constante(interno)
                            if unidad is None:
                                self.resultados.append((ln, o, False, "Constante dentro de dup() inválida"))
                            elif unidad > 1:
                                self.resultados.append((ln, o, False, "Constante dentro de db dup(...) excede tamaño byte"))
                            else:
                                tam_total = unidad * cantidad
                                self.agregar_simbolo(nombre, 'db_dup_num', 'DATA', tam_total, self.offset_datos)
                                self.resultados.append((ln, o, True, f"Declaración db ... dup(...) válida ({cantidad} x byte)"))
                                self.offset_datos += tam_total
                    elif directiva == 'dw':
                        unidad_tam = None
                        if interno.startswith("'") and interno.endswith("'"):
                            self.resultados.append((ln, o, False, "dw dup(...) con carácter no es válido"))
                        else:
                            unidad_tam = tam_constante(interno)
                            if unidad_tam is None:
                                self.resultados.append((ln, o, False, "Constante dentro de dup() inválida"))
                            elif unidad_tam < 2:
                                tam_total = 2 * cantidad
                                self.agregar_simbolo(nombre, 'dw_dup_num', 'DATA', tam_total, self.offset_datos)
                                self.resultados.append((ln, o, True, f"Declaración dw ... dup(...) válida (promoción a word)"))
                                self.offset_datos += tam_total
                            else:
                                tam_total = unidad_tam * cantidad
                                self.agregar_simbolo(nombre, 'dw_dup_num', 'DATA', tam_total, self.offset_datos)
                                self.resultados.append((ln, o, True, f"Declaración dw ... dup(...) válida ({cantidad} x word)"))
                                self.offset_datos += tam_total
                else:
                    if directiva == 'db':
                        if operando.startswith("'") and operando.endswith("'"):
                            tam_unidad = len(operando[1:-1])
                            self.agregar_simbolo(nombre, 'db_char', 'DATA', tam_unidad, self.offset_datos)
                            self.resultados.append((ln, o, True, "Declaración db con carácter válida"))
                            self.offset_datos += tam_unidad
                        else:
                            s = tam_constante(operando)
                            if s is None:
                                self.resultados.append((ln, o, False, "Constante para db inválida"))
                            elif s > 1:
                                self.resultados.append((ln, o, False, "Valor para db excede 1 byte"))
                            else:
                                self.agregar_simbolo(nombre, 'db_num', 'DATA', 1, self.offset_datos)
                                self.resultados.append((ln, o, True, "Declaración db con número válida"))
                                self.offset_datos += 1
                    elif directiva == 'dw':
                        if operando.startswith("'") and operando.endswith("'"):
                            self.resultados.append((ln, o, False, "dw con carácter no es habitual; use db"))
                        else:
                            s = tam_constante(operando)
                            if s is None:
                                self.resultados.append((ln, o, False, "Constante para dw inválida"))
                            else:
                                size_used = 2 if s <= 2 else s
                                self.agregar_simbolo(nombre, 'dw_num', 'DATA', size_used, self.offset_datos)
                                self.resultados.append((ln, o, True, "Declaración dw válida"))
                                self.offset_datos += size_used
            else:
                self.resultados.append((ln, o, False, "Sintaxis en DATA no reconocida"))
            index += 1
        self.resultados.append((lineno, orig, False, "Falta 'ends' para cerrar .data"))
        return index

    def _procesar_code(self, index):
        lineno, orig, clean = self.lineas[index]
        self.resultados.append((lineno, orig, True, "Inicio de segmento CODE"))
        index += 1
        while index < len(self.lineas):
            ln, o, cl = self.lineas[index]
            if not cl:
                self.resultados.append((ln, o, True, "Línea vacía dentro de CODE"))
                index += 1
                continue
            if re.match(r'(?i)ends\b', cl):
                self.resultados.append((ln, o, True, "Fin de segmento CODE"))
                return index + 1

            m_label = re.match(r'^\s*([A-Za-z_@.$?][A-Za-z0-9_@.$?]*):\s*$', cl)
            if m_label:
                etiqueta = m_label.group(1)
                if etiqueta.upper() in self.etiquetas_definidas:
                    self.resultados.append((ln, o, False, f"Etiqueta '{etiqueta}' ya definida"))
                else:
                    self.etiquetas_definidas[etiqueta.upper()] = self.direccion_instr
                    self.agregar_simbolo(etiqueta, 'label', 'CODE', 0, self.direccion_instr)
                    self.resultados.append((ln, o, True, f"Etiqueta '{etiqueta}' definida"))
                index += 1
                continue

            # Parse instruccion y operandos
            parts = re.split(r'\s+', cl, maxsplit=1)
            mnemonic = parts[0].upper()
            parte_operandos = parts[1] if len(parts) > 1 else ""
            parte_operandos = parte_operandos.strip()
            operandos = [p.strip() for p in re.split(r'\s*,\s*', parte_operandos) if p.strip()]

            # Validar mnemonico
            base_mn = re.match(r'[A-Za-z]+', mnemonic)
            base = base_mn.group().upper() if base_mn else mnemonic
            if base not in INSTRUCCIONES_ASIGNADAS:
                self.resultados.append((ln, o, False, f"Instrucción desconocida: {base}"))
                self.direccion_instr += 1
                index += 1
                continue

            # validar numero de operandos
            permitido = self.cuenta_operandos.get(base, (0,2))  # por defecto 0..2
            if not (permitido[0] <= len(operandos) <= permitido[1]):
                self.resultados.append((ln, o, False, f"Número de operandos inválido para {base}: {len(operandos)} esperado {permitido}"))
                self.direccion_instr += 1
                index += 1
                continue

            # validar operandos - tipos y tamaños
            tamanos_operandos = []
            tipos_operandos = []
            errores_operandos = []
            for op in operandos:
                op_up = op.upper()
                # manejar PTRs
                if re.search(r'\bBYTE PTR\b', op_up) or re.search(r'\bWORD PTR\b', op_up):
                    if re.search(r'\bBYTE PTR\b', op_up):
                        tamanos_operandos.append(1)
                        tipos_operandos.append('mem_byte')
                    else:
                        tamanos_operandos.append(2)
                        tipos_operandos.append('mem_word')
                    continue
                # memoria [ ... ]
                if re.match(r'^\[.*\]$', op):
                    tipos_operandos.append('memory')
                    inner = op[1:-1].strip()
                    if inner.upper() in self.simbolos_definidos:
                        sym = self.simbolos_definidos[inner.upper()]
                        tamanos_operandos.append(sym['size'])
                    else:
                        tamanos_operandos.append(None)
                    continue
                # registro?
                if op_up in REGISTROS_8086:
                    tipos_operandos.append('reg')
                    tamanos_operandos.append(tam_registro(op_up))
                    continue
                # constante?
                if clasificar_elemento(op) in ("CONSTANTE DECIMAL","CONSTANTE HEXADECIMAL","CONSTANTE BINARIA","CONSTANTE DE CARACTER"):
                    tipos_operandos.append('const')
                    tamanos_operandos.append(tam_constante(op))
                    continue
                # símbolo (posible variable o etiqueta)
                if clasificar_elemento(op) == "SIMBOLO":
                    tipos_operandos.append('symbol')
                    symu = op_up
                    if symu in self.simbolos_definidos:
                        tamanos_operandos.append(self.simbolos_definidos[symu]['size'])
                    else:
                        tamanos_operandos.append(None)
                    continue
                # fallback
                tipos_operandos.append('unknown')
                tamanos_operandos.append(None)

            # chequeos semánticos particulares
            sem_err = False
            # para instrucciones de transferencia que usan etiquetas (JMP, JE, JNE, CALL)
            if base.startswith('J') or base in ('JMP','CALL'):
                if len(operandos) >= 1:
                    destino = operandos[0]
                    if clasificar_elemento(destino) == "SIMBOLO":
                        if destino.upper() not in self.etiquetas_definidas:
                            self.resultados.append((ln, o, False, f"Referencia a etiqueta no definida: {destino}"))
                            sem_err = True
            # para MOV validar tamaños iguales (excepto when PTR con size)
            if not sem_err and base == 'MOV' and len(operandos) == 2:
                s1 = tamanos_operandos[0]
                s2 = tamanos_operandos[1]
                if s1 is None or s2 is None:
                    self.resultados.append((ln, o, True, "MOV: no fue posible verificar tamaños (símbolo no definido todavía)"))
                    self.direccion_instr += 1
                    index += 1
                    continue
                if s1 != s2:
                    self.resultados.append((ln, o, False, f"MOV con operandos de distinto tamaño ({s1} vs {s2})"))
                    sem_err = True

            if sem_err:
                self.direccion_instr += 1
                index += 1
                continue

            # si llegamos aquí, instrucción válida (al menos en comprobaciones implementadas)
            self.resultados.append((ln, o, True, f"Instrucción '{base}' válida"))
            self.direccion_instr += 1
            index += 1

        # si no se cerró con ends
        self.resultados.append((lineno, orig, False, "Falta 'ends' para cerrar .code"))
        return index


# REPORTE FASE A (LECTURA Y SEPARACION)
# ================================================================

class ReporteFaseA:
    def __init__(self, master, contenido_fuente, lista_de_tokens):
        window = Toplevel(master)
        window.title("Lectura y Separación de Elementos")
        window.geometry("750x620")

        self.font_text = Font(family="Consolas", size=10)
        self.contenido_fuente = contenido_fuente
        self.lista = lista_de_tokens
        self.tokens_por_pagina = 30
        self.pagina_actual = 0
        self.total_paginas = (len(self.lista) - 1) // self.tokens_por_pagina + 1

        # Marco principal
        output_frame = Frame(window, padx=5, pady=5)
        output_frame.pack(pady=10, padx=10, fill='both', expand=True)

        # Área de texto con scroll
        self.result_area = Text(output_frame, height=30, width=90, wrap='none', font=self.font_text)
        scrollbar_y = Scrollbar(output_frame, orient='vertical', command=self.result_area.yview)
        scrollbar_x = Scrollbar(output_frame, orient='horizontal', command=self.result_area.xview)
        self.result_area.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        scrollbar_y.pack(side='right', fill='y')
        scrollbar_x.pack(side='bottom', fill='x')
        self.result_area.pack(fill='both', expand=True)

        # Controles de paginación
        control_frame = Frame(window)
        control_frame.pack(pady=5)

        self.btn_prev = Button(control_frame, text="⟨ Anterior", command=self.pagina_anterior)
        self.btn_next = Button(control_frame, text="Siguiente ⟩", command=self.pagina_siguiente)
        self.lbl_pagina = Label(control_frame, text="")

        self.btn_prev.grid(row=0, column=0, padx=5)
        self.lbl_pagina.grid(row=0, column=1, padx=10)
        self.btn_next.grid(row=0, column=2, padx=5)

        self.mostrar_pagina()

    def mostrar_pagina(self):
        self.result_area.delete('1.0', END)
        self.result_area.insert(END, "--- LECTURA Y SEPARACIÓN DE ELEMENTOS ---\n\n")

        if self.pagina_actual == 0:
            self.result_area.insert(END, "1. CONTENIDO COMPLETO DEL ARCHIVO:\n")
            self.result_area.insert(END, self.contenido_fuente)
            self.result_area.insert(END, "\n\n" + "=" * 50 + "\n\n")

        self.result_area.insert(END, f"2. ELEMENTOS ENCONTRADOS (Página {self.pagina_actual + 1}/{self.total_paginas})\n")
        self.result_area.insert(END, "-" * 60 + "\n")

        inicio = self.pagina_actual * self.tokens_por_pagina
        fin = inicio + self.tokens_por_pagina
        for i, token in enumerate(self.lista[inicio:fin], start=inicio + 1):
            self.result_area.insert(END, f"[{i:03d}] {token}\n")

        self.lbl_pagina.config(text=f"Página {self.pagina_actual + 1} de {self.total_paginas}")
        self.btn_prev.config(state='normal' if self.pagina_actual > 0 else 'disabled')
        self.btn_next.config(state='normal' if self.pagina_actual < self.total_paginas - 1 else 'disabled')

    def pagina_siguiente(self):
        if self.pagina_actual < self.total_paginas - 1:
            self.pagina_actual += 1
            self.mostrar_pagina()

    def pagina_anterior(self):
        if self.pagina_actual > 0:
            self.pagina_actual -= 1
            self.mostrar_pagina()


# REPORTE FASE B (CLASIFICACION SIN DETALLE)
# ================================================================

class ReporteFaseB:
    def __init__(self, master, lista_de_tokens):
        window = Toplevel(master)
        window.title("Clasificación de Elementos")
        window.geometry("750x620")

        self.font_text = Font(family="Consolas", size=10)
        self.lista = lista_de_tokens
        self.tokens_por_pagina = 30
        self.pagina_actual = 0
        self.total_paginas = (len(self.lista) - 1) // self.tokens_por_pagina + 1

        # Marco principal
        output_frame = Frame(window, padx=5, pady=5)
        output_frame.pack(pady=10, padx=10, fill='both', expand=True)

        # Área de texto
        self.result_area = Text(output_frame, height=30, width=80, wrap='none', font=self.font_text)
        scrollbar_y = Scrollbar(output_frame, orient='vertical', command=self.result_area.yview)
        scrollbar_x = Scrollbar(output_frame, orient='horizontal', command=self.result_area.xview)
        self.result_area.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        scrollbar_y.pack(side='right', fill='y')
        scrollbar_x.pack(side='bottom', fill='x')
        self.result_area.pack(fill='both', expand=True)

        # Controles de paginación
        control_frame = Frame(window)
        control_frame.pack(pady=5)

        self.btn_prev = Button(control_frame, text="⟨ Anterior", command=self.pagina_anterior)
        self.btn_next = Button(control_frame, text="Siguiente ⟩", command=self.pagina_siguiente)
        self.lbl_pagina = Label(control_frame, text="")

        self.btn_prev.grid(row=0, column=0, padx=5)
        self.lbl_pagina.grid(row=0, column=1, padx=10)
        self.btn_next.grid(row=0, column=2, padx=5)

        # Mostrar primera página
        self.mostrar_pagina()

    def mostrar_pagina(self):
        self.result_area.delete('1.0', END)
        self.result_area.insert(END, "--- REPORTE DE CLASIFICACIÓN ---\n\n")
        self.result_area.insert(END, f"{'No.':<5} {'ELEMENTO':<25} {'TIPO DE ELEMENTO'}\n")
        self.result_area.insert(END, "=" * 60 + "\n")

        inicio = self.pagina_actual * self.tokens_por_pagina
        fin = inicio + self.tokens_por_pagina
        errores = []

        for i, elemento in enumerate(self.lista[inicio:fin], start=inicio + 1):
            tipo = clasificar_elemento(elemento)
            self.result_area.insert(END, f"{i:<5} {elemento:<25} {tipo}\n")
            if tipo == 'ELEMENTO NO IDENTIFICADO':
                errores.append(f"Elemento {i}: '{elemento}'")

        self.result_area.insert(END, "\n" + "=" * 60 + "\n")
        self.lbl_pagina.config(text=f"Página {self.pagina_actual + 1} de {self.total_paginas}")

        self.btn_prev.config(state='normal' if self.pagina_actual > 0 else 'disabled')
        self.btn_next.config(state='normal' if self.pagina_actual < self.total_paginas - 1 else 'disabled')

    def pagina_siguiente(self):
        if self.pagina_actual < self.total_paginas - 1:
            self.pagina_actual += 1
            self.mostrar_pagina()

    def pagina_anterior(self):
        if self.pagina_actual > 0:
            self.pagina_actual -= 1
            self.mostrar_pagina()




# NUEVO REPORTE: Fase C - SINTAXIS Y SEMÁNTICA
# ------------------------------------------------------------
class ReporteFaseC:
    def __init__(self, master, resultados, tabla_simbolos):
        window = Toplevel(master)
        window.title("Fase 2 - Análisis Sintáctico y Semántico")
        window.geometry("1000x700")  # un poco más ancho para que se vea mejor

        self.font_text = Font(family="Consolas", size=10)

        # Panel superior: resultados por línea (paginado)
        top_frame = Frame(window, padx=5, pady=5)
        top_frame.pack(fill='both', expand=True)

        # Aumenté el width a 150 para evitar saltos de línea
        self.result_area = Text(top_frame, height=28, width=150, wrap='none', font=self.font_text)
        scrollbar_y = Scrollbar(top_frame, orient='vertical', command=self.result_area.yview)
        scrollbar_x = Scrollbar(top_frame, orient='horizontal', command=self.result_area.xview)
        self.result_area.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        scrollbar_y.pack(side='right', fill='y')
        scrollbar_x.pack(side='bottom', fill='x')
        self.result_area.pack(fill='both', expand=True)

        # Encabezados con más espacio para "Mensaje"
        self.result_area.insert(END, "---- RESULTADOS ANÁLISIS SINTÁCTICO Y SEMÁNTICO ----\n\n")
        self.result_area.insert(END, f"{'Línea':<6} {'Resultado':<12} {'Mensaje':<80}\n")
        self.result_area.insert(END, "-"*140 + "\n")

        # Filas
        for (lineno, orig, ok, msg) in resultados:
            estado = "Correcta" if ok else "Incorrecta"
            self.result_area.insert(END, f"{lineno:<6} {estado:<12} {msg:<80}\n")

            # Mostrar la línea original
            if orig.strip():
                self.result_area.insert(END, f"      {orig.strip()}\n")

        self.result_area.insert(END, "\n" + "="*140 + "\n\n")

        # Panel inferior: tabla de símbolos
        bottom_frame = Frame(window, padx=5, pady=5)
        bottom_frame.pack(fill='both', expand=False)

        lbl = Label(bottom_frame, text="TABLA DE SÍMBOLOS", font=Font(family="Helvetica", size=12, weight="bold"))
        lbl.pack()

        sym_text = Text(bottom_frame, height=10, width=150, wrap='none', font=self.font_text)
        scroll_sym = Scrollbar(bottom_frame, orient='vertical', command=sym_text.yview)
        sym_text.configure(yscrollcommand=scroll_sym.set)
        scroll_sym.pack(side='right', fill='y')
        sym_text.pack(fill='both', expand=True)

        sym_text.insert(END, f"{'Nombre':<20} {'Tipo':<18} {'Segmento':<10} {'Tamaño':<8} {'Dirección'}\n")
        sym_text.insert(END, "-"*140 + "\n")

        for sym in tabla_simbolos:
            sym_text.insert(END,
                f"{sym['name']:<20} {sym['type']:<18} {sym['segment']:<10} {str(sym['size']):<8} {sym['addr']}\n"
            )

# ------------------------------------------------------------
# INTERFAZ PRINCIPAL (se conserva tu AnalizadorGUI pero se integra fase2)
# ------------------------------------------------------------

class AnalizadorGUI:
    def __init__(self, master):
        self.master = master
        master.title("Analizador Léxico y Sintáctico")
        master.geometry("650x300")
        master.configure(bg="#e1e6db")

        self.filepath = ""
        self.last_contenido = None
        self.last_tokens = None
        self.last_filepath = None

        self.font_header = Font(family="Helvetica", size=16, weight="bold")
        self.font_button = Font(family="Helvetica", size=11, weight="bold")
        self.font_label = Font(family="Helvetica", size=10)

        Label(master, text="PROYECTO: ANALIZADOR LÉXICO ENSAMBLADOR", font=self.font_header, bg="#e1e6db").pack(pady=20)

        control_frame = Frame(master, bg="#e1e6db", padx=15, pady=15, relief='raised', bd=2)
        control_frame.pack(pady=5, padx=20, fill='x')

        self.label_path = Label(control_frame, text="Ningún archivo seleccionado", width=45, anchor="w", bg="#e1e6db", font=self.font_label)
        self.label_path.pack(side="left", padx=5)

        self.browse_button = Button(control_frame, text="Seleccionar Archivo", command=self.browse_file, font=self.font_button, bg="#0d0d0e", fg="white")
        self.browse_button.pack(side="left", padx=10)

        # Botones separados para AB y C
        button_frame = Frame(master, bg="#e1e6db")
        button_frame.pack(pady=15)

        self.ab_button = Button(button_frame, text="ANÁLISIS FASE A/B", command=self.analyze_ab, state='disabled', font=self.font_button, bg="#0d0d0e", fg="white")
        self.c_button = Button(button_frame, text="ANÁLISIS FASE C", command=self.analyze_c, state='disabled', font=self.font_button, bg="#0d0d0e", fg="white")

        self.ab_button.pack(side="left", padx=10)
        self.c_button.pack(side="left", padx=10)

    def browse_file(self):
        self.filepath = filedialog.askopenfilename(
            defaultextension=".*",
            filetypes=[("Archivos Ensamblador", "*.asm"), ("Todos los Archivos", "*.*")]
        )
        if self.filepath:
            self.label_path.config(text=f"Ruta: {os.path.basename(self.filepath)}")
            self.ab_button.config(state='normal')
            self.c_button.config(state='normal')
            # reset cache si cambió archivo
            if self.last_filepath != self.filepath:
                self.last_contenido = None
                self.last_tokens = None
                self.last_filepath = self.filepath
        else:
            self.label_path.config(text="Ningún archivo seleccionado")
            self.ab_button.config(state='disabled')
            self.c_button.config(state='disabled')

    def analyze_ab(self):
        if not self.filepath:
            messagebox.showerror("Error", "Debe seleccionar un archivo primero.")
            return

        if not self.filepath.lower().endswith('.asm'):
            messagebox.showerror("Error", "El archivo debe tener la extensión '.asm'.")
            return

        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                contenido_fuente = f.read()

            lista_de_tokens = limpiar_y_separar_codigo(contenido_fuente)
            # Mostrar reportes A y B
            ReporteFaseA(self.master, contenido_fuente, lista_de_tokens)
            ReporteFaseB(self.master, lista_de_tokens)

            # guardar en cache para posible uso posterior
            self.last_contenido = contenido_fuente
            self.last_tokens = lista_de_tokens
            self.last_filepath = self.filepath

        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error al procesar el archivo:\n{e}")

    def analyze_c(self):
        if not self.filepath:
            messagebox.showerror("Error", "Debe seleccionar un archivo primero.")
            return

        if not self.filepath.lower().endswith('.asm'):
            messagebox.showerror("Error", "El archivo debe tener la extensión '.asm'.")
            return

        try:
            # usar cache si corresponde, sino leer de archivo
            if self.last_contenido and self.last_filepath == self.filepath:
                contenido_fuente = self.last_contenido
            else:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    contenido_fuente = f.read()
                # actualizar cache pero no obligatorio
                self.last_contenido = contenido_fuente
                self.last_filepath = self.filepath

            analizador = AnalizadorSintactico(contenido_fuente)
            resultados, tabla_simbolos = analizador.analizar()
            ReporteFaseC(self.master, resultados, tabla_simbolos)

        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error al procesar el archivo:\n{e}")

# EJECUCION PRINCIPAL
# ================================================================

if __name__ == "__main__":
    root = Tk()
    app = AnalizadorGUI(root)
    root.mainloop()
