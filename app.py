from reportlab.lib.colors import black
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.pagesizes import A4
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime, date, timedelta
import os
import shutil
import csv
import pandas as pd

import matplotlib
matplotlib.use("TkAgg")


try:
    from tkcalendar import DateEntry
    TEM_CALENDARIO = True
except:
    TEM_CALENDARIO = False

DB_NAME = "financeiro.db"
BACKUP_DIR = "backup"
MAX_BACKUPS = 10

# ---------------- BANCO ----------------


def conectar():
    return sqlite3.connect(DB_NAME)


def criar_tabelas():
    con = conectar()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS contas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            tipo TEXT,
            valor_padrao REAL,
            vencimento INTEGER,
            obs TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS boletos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conta_id INTEGER,
            descricao TEXT,
            valor REAL,
            vencimento DATE,
            status TEXT,
            data_pagamento DATE,
            forma_pagamento TEXT,
            FOREIGN KEY(conta_id) REFERENCES contas(id)
        )
    """)

    con.commit()
    con.close()


def atualizar_atrasados():
    con = conectar()
    cur = con.cursor()
    cur.execute("""
        UPDATE boletos
        SET status='Atrasado'
        WHERE status='Pendente' AND vencimento < DATE('now')
    """)
    con.commit()
    con.close()

# ---------------- BACKUP ----------------


def backup_automatico():
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)

    hoje = datetime.now().strftime("%Y%m%d")
    nome_backup = f"financeiro_backup_{hoje}.db"
    destino = os.path.join(BACKUP_DIR, nome_backup)

    if not os.path.exists(destino) and os.path.exists(DB_NAME):
        shutil.copy(DB_NAME, destino)

    backups = sorted(os.listdir(BACKUP_DIR))
    if len(backups) > MAX_BACKUPS:
        for arq in backups[:-MAX_BACKUPS]:
            os.remove(os.path.join(BACKUP_DIR, arq))

# ---------------- APP ----------------


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema Financeiro - Contas e Boletos")
        self.geometry("1300x750")

        criar_tabelas()
        atualizar_atrasados()
        backup_automatico()

        self.dias_aviso = tk.IntVar(value=3)

        self.menu_lateral()
        self.frame_principal = tk.Frame(self)
        self.frame_principal.pack(fill="both", expand=True)

        self.after(1000, self.mostrar_lembretes)
        self.tela_dashboard()

    # ---------------- MENU ----------------

    def menu_lateral(self):
        menu = tk.Frame(self, bg="#2c3e50", width=200)
        menu.pack(side="left", fill="y")

        botoes = [
            ("Dashboard", self.tela_dashboard),
            ("Contas", self.tela_contas),
            ("Boletos", self.tela_boletos),
            ("Relatórios", self.tela_relatorios)
        ]

        for texto, cmd in botoes:
            tk.Button(menu, text=texto, command=cmd,
                      bg="#34495e", fg="white", height=2).pack(fill="x", padx=10, pady=5)

    def limpar_tela(self):
        for w in self.frame_principal.winfo_children():
            w.destroy()

    # ---------------- LEMBRETES ----------------

    def mostrar_lembretes(self):
        dias = self.dias_aviso.get()
        hoje = date.today()
        limite = hoje + timedelta(days=dias)

        con = conectar()
        cur = con.cursor()

        cur.execute("""
            SELECT descricao, valor, vencimento FROM boletos
            WHERE status='Pendente' AND vencimento BETWEEN ? AND ?
        """, (hoje.isoformat(), limite.isoformat()))

        boletos = cur.fetchall()
        con.close()

        if boletos:
            texto = f"Boletos vencendo nos próximos {dias} dias:\n\n"
            for d in boletos:
                texto += f"{d[0]} - R$ {d[1]:.2f} - {d[2]}\n"
            messagebox.showwarning("Lembrete", texto)

    # ---------------- DASHBOARD ----------------

    def tela_dashboard(self):
        self.limpar_tela()

        tk.Label(self.frame_principal, text="Resumo Financeiro",
                 font=("Arial", 18)).pack(pady=10)

        con = conectar()
        cur = con.cursor()

        cur.execute("SELECT SUM(valor) FROM boletos WHERE status='Pendente'")
        pendente = cur.fetchone()[0] or 0

        cur.execute("SELECT SUM(valor) FROM boletos WHERE status='Pago'")
        pago = cur.fetchone()[0] or 0

        cur.execute("SELECT COUNT(*) FROM boletos WHERE status='Atrasado'")
        atrasado = cur.fetchone()[0]

        con.close()

        info = tk.Frame(self.frame_principal)
        info.pack(pady=20)

        tk.Label(info, text=f"Total Pendente: R$ {pendente:.2f}", font=(
            "Arial", 14)).grid(row=0, column=0, padx=20)
        tk.Label(info, text=f"Total Pago: R$ {pago:.2f}", font=(
            "Arial", 14)).grid(row=0, column=1, padx=20)
        tk.Label(info, text=f"Boletos Atrasados: {atrasado}", font=(
            "Arial", 14)).grid(row=0, column=2, padx=20)

        cfg = tk.Frame(self.frame_principal)
        cfg.pack(pady=10)

        tk.Label(cfg, text="Avisar com quantos dias de antecedência?").pack(
            side="left")
        tk.Entry(cfg, textvariable=self.dias_aviso,
                 width=5).pack(side="left", padx=5)
        tk.Label(cfg, text="dias").pack(side="left")

    # ---------------- CONTAS ----------------

    def tela_contas(self):
        self.limpar_tela()

        tk.Label(self.frame_principal, text="Cadastro de Contas",
                 font=("Arial", 16)).pack(pady=10)

        form = tk.Frame(self.frame_principal)
        form.pack()

        campos = ["Nome", "Tipo", "Valor Padrão", "Vencimento", "Obs"]
        self.conta_vars = {}

        for i, c in enumerate(campos):
            tk.Label(form, text=c).grid(row=i, column=0, sticky="w")
            var = tk.StringVar()
            tk.Entry(form, textvariable=var, width=30).grid(row=i, column=1)
            self.conta_vars[c] = var

        tk.Button(form, text="Salvar Conta", command=self.salvar_conta).grid(
            row=6, columnspan=2, pady=10)

        self.lista_contas = self.criar_treeview(self.frame_principal,
                                                ("id", "nome", "tipo", "valor", "venc"))

        self.carregar_contas()

    def salvar_conta(self):
        v = self.conta_vars

        if not v["Nome"].get():
            messagebox.showerror("Erro", "Nome obrigatório")
            return

        try:
            valor = float(v["Valor Padrão"].get() or 0)
        except:
            messagebox.showerror("Erro", "Valor inválido")
            return

        con = conectar()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO contas (nome, tipo, valor_padrao, vencimento, obs)
            VALUES (?,?,?,?,?)
        """, (
            v["Nome"].get(), v["Tipo"].get(
            ), valor, v["Vencimento"].get(), v["Obs"].get()
        ))

        con.commit()
        con.close()

        self.carregar_contas()
        messagebox.showinfo("OK", "Conta salva")

    def carregar_contas(self):
        self.lista_contas.delete(*self.lista_contas.get_children())

        con = conectar()
        cur = con.cursor()
        cur.execute("SELECT id,nome,tipo,valor_padrao,vencimento FROM contas")

        for row in cur.fetchall():
            self.lista_contas.insert("", "end", values=row)

        con.close()

    # ---------------- BOLETOS ----------------

    def tela_boletos(self):
        self.limpar_tela()

        tk.Label(self.frame_principal, text="Cadastro de Boletos",
                 font=("Arial", 16)).pack(pady=10)

        form = tk.Frame(self.frame_principal)
        form.pack()

        labels = ["Conta", "Descrição", "Valor",
                  "Vencimento", "Forma Pagamento"]
        for i, l in enumerate(labels):
            tk.Label(form, text=l).grid(row=i, column=0)

        self.cb_contas = ttk.Combobox(form, width=27)
        self.cb_contas.grid(row=0, column=1)

        self.var_desc = tk.StringVar()
        self.var_valor = tk.StringVar()
        self.var_forma = tk.StringVar()

        tk.Entry(form, textvariable=self.var_desc).grid(row=1, column=1)
        tk.Entry(form, textvariable=self.var_valor).grid(row=2, column=1)

        if TEM_CALENDARIO:
            self.date_entry = DateEntry(form, date_pattern='yyyy-mm-dd')
        else:
            self.date_entry = tk.Entry(form)

        self.date_entry.grid(row=3, column=1)

        ttk.Combobox(form, textvariable=self.var_forma,
                     values=["Dinheiro", "PIX", "Cartão",
                             "Boleto", "Transferência"]
                     ).grid(row=4, column=1)

        tk.Button(form, text="Salvar Boleto", command=self.salvar_boleto).grid(
            row=5, columnspan=2, pady=10)

        btns = tk.Frame(self.frame_principal)
        btns.pack(pady=5)

        for t, c in [
            ("Marcar como Pago", self.marcar_pago),
            ("Importar CSV", self.importar_csv),
            ("Exportar Excel", self.exportar_excel),
            ("Exportar PDF", self.exportar_pdf)
        ]:
            tk.Button(btns, text=t, command=c).pack(side="left", padx=5)

        self.lista_boletos = self.criar_treeview(self.frame_principal,
                                                 ("id", "conta", "desc", "valor", "venc", "status", "forma"))

        self.lista_boletos.tag_configure("Pago", background="#d4edda")
        self.lista_boletos.tag_configure("Atrasado", background="#f8d7da")
        self.lista_boletos.tag_configure("Pendente", background="#fff3cd")

        self.carregar_contas_combobox()
        self.carregar_boletos()

    def criar_treeview(self, parent, cols):
        frame = tk.Frame(parent)
        frame.pack(fill="both", expand=True)

        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=120)

        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)

        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        return tree

    def carregar_contas_combobox(self):
        con = conectar()
        cur = con.cursor()
        cur.execute("SELECT id,nome FROM contas")

        self.contas_dict = {}
        nomes = []

        for i, n in cur.fetchall():
            self.contas_dict[n] = i
            nomes.append(n)

        self.cb_contas["values"] = nomes
        con.close()

    def salvar_boleto(self):
        if not self.cb_contas.get():
            messagebox.showerror("Erro", "Selecione a conta")
            return

        try:
            valor = float(self.var_valor.get())
        except:
            messagebox.showerror("Erro", "Valor inválido")
            return

        venc = self.date_entry.get()

        con = conectar()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO boletos
            (conta_id, descricao, valor, vencimento, status, forma_pagamento)
            VALUES (?,?,?,?,?,?)
        """, (
            self.contas_dict[self.cb_contas.get()],
            self.var_desc.get(),
            valor,
            venc,
            "Pendente",
            self.var_forma.get()
        ))

        con.commit()
        con.close()

        self.carregar_boletos()
        messagebox.showinfo("OK", "Boleto salvo")

    def carregar_boletos(self):
        self.lista_boletos.delete(*self.lista_boletos.get_children())

        con = conectar()
        cur = con.cursor()

        cur.execute("""
            SELECT b.id, c.nome, b.descricao, b.valor, b.vencimento, b.status, b.forma_pagamento
            FROM boletos b JOIN contas c ON c.id=b.conta_id
        """)

        for row in cur.fetchall():
            self.lista_boletos.insert("", "end", values=row, tags=(row[5],))

        con.close()

    def marcar_pago(self):
        item = self.lista_boletos.focus()
        if not item:
            messagebox.showwarning("Aviso", "Selecione um boleto")
            return

        boleto_id = self.lista_boletos.item(item)["values"][0]

        con = conectar()
        cur = con.cursor()
        cur.execute("""
            UPDATE boletos SET status='Pago', data_pagamento=DATE('now')
            WHERE id=?
        """, (boleto_id,))
        con.commit()
        con.close()

        self.carregar_boletos()

    # ---------------- CSV ----------------

    def importar_csv(self):
        caminho = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not caminho:
            return

        con = conectar()
        cur = con.cursor()

        with open(caminho, encoding="utf-8") as f:
            leitor = csv.DictReader(f)

            if not {"conta", "descricao", "valor", "vencimento"}.issubset(leitor.fieldnames):
                messagebox.showerror("Erro", "CSV inválido")
                return

            for row in leitor:
                conta = row["conta"]

                cur.execute("SELECT id FROM contas WHERE nome=?", (conta,))
                r = cur.fetchone()

                if r:
                    conta_id = r[0]
                else:
                    cur.execute(
                        "INSERT INTO contas (nome) VALUES (?)", (conta,))
                    conta_id = cur.lastrowid

                cur.execute("""
                    INSERT INTO boletos (conta_id, descricao, valor, vencimento, status)
                    VALUES (?,?,?,?,?)
                """, (conta_id, row["descricao"], float(row["valor"]), row["vencimento"], "Pendente"))

        con.commit()
        con.close()

        self.carregar_boletos()
        messagebox.showinfo("OK", "Importado com sucesso")

    # ---------------- EXPORTAÇÃO ----------------

    def obter_dados_boletos(self):
        con = conectar()
        df = pd.read_sql_query("""
            SELECT c.nome conta, c.tipo, b.descricao, b.valor, b.vencimento, b.status, b.forma_pagamento
            FROM boletos b JOIN contas c ON c.id=b.conta_id
        """, con)
        con.close()
        return df

    def exportar_excel(self):
        df = self.obter_dados_boletos()
        caminho = filedialog.asksaveasfilename(defaultextension=".xlsx")
        if caminho:
            df.to_excel(caminho, index=False)
            messagebox.showinfo("OK", "Exportado")

    def exportar_pdf(self):
        df = self.obter_dados_boletos()
        caminho = filedialog.asksaveasfilename(defaultextension=".pdf")
        if not caminho:
            return

        doc = SimpleDocTemplate(caminho, pagesize=A4)
        styles = getSampleStyleSheet()

        elementos = [Paragraph("Relatório de Boletos", styles["Title"])]

        data = [df.columns.tolist()] + df.values.tolist()
        tabela = Table(data)

        tabela.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, black)]))

        elementos.append(tabela)
        doc.build(elementos)

        messagebox.showinfo("OK", "PDF gerado")

    # ---------------- RELATÓRIOS ----------------

    def tela_relatorios(self):
        self.limpar_tela()

        tk.Label(self.frame_principal, text="Relatórios",
                 font=("Arial", 16)).pack(pady=10)

        filtro = tk.Frame(self.frame_principal)
        filtro.pack()

        tk.Label(filtro, text="Início").grid(row=0, column=0)
        tk.Label(filtro, text="Fim").grid(row=0, column=2)

        self.dt_inicio = DateEntry(filtro, date_pattern='yyyy-mm-dd')
        self.dt_fim = DateEntry(filtro, date_pattern='yyyy-mm-dd')

        self.dt_inicio.grid(row=0, column=1)
        self.dt_fim.grid(row=0, column=3)

        tk.Button(filtro, text="Gerar", command=self.gerar_graficos).grid(
            row=0, column=4, padx=10)

        self.frame_graficos = tk.Frame(self.frame_principal)
        self.frame_graficos.pack(fill="both", expand=True)

    def gerar_graficos(self):
        for w in self.frame_graficos.winfo_children():
            w.destroy()

        ini = self.dt_inicio.get()
        fim = self.dt_fim.get()

        con = conectar()
        cur = con.cursor()

        cur.execute("""
            SELECT status, SUM(valor) FROM boletos
            WHERE vencimento BETWEEN ? AND ?
            GROUP BY status
        """, (ini, fim))

        dados = cur.fetchall()
        con.close()

        if dados:
            labels = [d[0] for d in dados]
            valores = [d[1] for d in dados]

            fig = Figure(figsize=(6, 4))
            ax = fig.add_subplot(111)
            ax.pie(valores, labels=labels, autopct="%1.1f%%")
            ax.set_title("Boletos por Status")

            canvas = FigureCanvasTkAgg(fig, master=self.frame_graficos)
            canvas.draw()
            canvas.get_tk_widget().pack()

# ---------------- MAIN ----------------


if __name__ == "__main__":
    app = App()
    app.mainloop()
