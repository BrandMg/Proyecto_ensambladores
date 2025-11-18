import os
import re
from tkinter import Tk, filedialog, Text, Button, Label, Scrollbar, END, Frame, messagebox, Toplevel
from tkinter.font import Font

# DEFINICIONES DE TOKENS
# ================================================================

INSTRUCCIONES_ASIGNADAS = {
    'CLD', 'CLI', 'MOVSB', 'MOVSW', 'XLATB', 'AAA', 'POP', 'IDIV', 'PUSH', 'DEC', 'ROR', 'SUB', 'XOR', 'AND',
    'JAE', 'JCXZ', 'JL', 'JNGE', 'JNP', 'JP'
}

SEUDOINSTRUCCIONES = {
    '.DATA', '.CODE', '.STACK', 'SEGMENT', 'ENDS', 'ASSUME', ".CODE SEGMENT", ".DATA SEGMENT", ".STACK SEGMENT", "BYTE PTR", "WORD PTR",
    'DB', 'DW', 'DD', 'DUP', 'EQU', 'ORG', 'END', 'OFFSET', 'PTR', 'LABEL', 'PROC', 'ENDP', 'MACRO', 'ENDM', '.MODEL', 'PUBLIC', 'EXTRN'
}

REGISTROS_8086 = {
    'AX', 'BX', 'CX', 'DX', 'SP', 'BP', 'SI', 'DI', 'AL', 'AH', 'BL', 'BH', 'CL', 'CH', 'DL', 'DH',
    'CS', 'DS', 'ES', 'SS', 'IP', 'FLAGS', '4'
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



# INTERFAZ PRINCIPAL
# ================================================================

class AnalizadorGUI:
    def __init__(self, master):
        self.master = master
        master.title("Analizador Lexicográfico")
        master.geometry("650x250")
        master.configure(bg="#e1e6db")

        self.filepath = ""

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

        self.analyze_button = Button(master, text="INICIAR ANÁLISIS", command=self.analyze_file, state='disabled', font=self.font_button, bg="#0d0d0e", fg="white")
        self.analyze_button.pack(pady=15)

    def browse_file(self):
        self.filepath = filedialog.askopenfilename(
            defaultextension=".*",
            filetypes=[("Archivos Ensamblador", "*.asm"), ("Todos los Archivos", "*.*")]
        )
        if self.filepath:
            self.label_path.config(text=f"Ruta: {os.path.basename(self.filepath)}")
            self.analyze_button.config(state='normal')
        else:
            self.label_path.config(text="Ningún archivo seleccionado")
            self.analyze_button.config(state='disabled')

    def analyze_file(self):
        if not self.filepath:
            messagebox.showerror("Error", "Debe seleccionar un archivo primero.")
            return

        if not self.filepath.lower().endswith('.asm'):
            messagebox.showerror("Error", "El archivo debe tener la extensión '.asm'.")
            return

        try:
            with open(self.filepath, 'r') as f:
                contenido_fuente = f.read()

            lista_de_tokens = limpiar_y_separar_codigo(contenido_fuente)

            ReporteFaseA(self.master, contenido_fuente, lista_de_tokens)
            ReporteFaseB(self.master, lista_de_tokens)

        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error al procesar el archivo:\n{e}")

# EJECUCION PRINCIPAL
# ================================================================

if __name__ == "__main__":
    root = Tk()
    app = AnalizadorGUI(root)
    root.mainloop()
