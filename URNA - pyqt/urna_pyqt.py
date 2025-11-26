import os
import pickle
import sys

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QMessageBox, QInputDialog,
    QGridLayout, QTextEdit
)
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

candidatos = []
eleitores = {}
ja_votaram = set()
UF_URNA = ""

ARQUIVO_VOTOS = 'votos.bin'
ARQUIVO_JA_VOTARAM = 'eleitores_que_votaram.txt'

CARGOS_INFO = {
    'F': {'nome': 'Deputado Federal', 'digitos': 4},
    'E': {'nome': 'Deputado Estadual', 'digitos': 5},
    'S': {'nome': 'Senador', 'digitos': 3},
    'G': {'nome': 'Governador', 'digitos': 2},
    'P': {'nome': 'Presidente', 'digitos': 2}
}
ORDEM_VOTACAO = ['F', 'E', 'S', 'G', 'P']

resultados_apurados = None 
total_votos_apurados = 0

def carregar_ja_votaram():
    if os.path.exists(ARQUIVO_JA_VOTARAM):
        try:
            with open(ARQUIVO_JA_VOTARAM, 'r') as f:
                for linha in f:
                    ja_votaram.add(linha.strip())
            return f"Log carregado: {len(ja_votaram)} votos registados anteriormente."
        except Exception as e:
            return f"Erro ao carregar log: {e}"
    return "Nenhum histórico de votação anterior."

def salvar_ja_votou(titulo):
    try:
        with open(ARQUIVO_JA_VOTARAM, 'a') as f:
            f.write(f"{titulo}\n")
        ja_votaram.add(titulo)
        return True
    except Exception:
        return False

def buscar_candidato(numero, cargo, estado_urna):
    for cand in candidatos:
        if cand['numero'] == numero and cand['cargo'] == cargo:
            if cargo != 'P' and cand['estado'] != estado_urna:
                continue
            return cand
    return None

class JanelaGrafico(QMainWindow):
    def __init__(self, titulo, votos_dict):
        super().__init__()
        self.setWindowTitle(titulo)
        self.setGeometry(100, 100, 600, 400)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        self.figure = Figure(figsize=(5, 4), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas)

        self.plotar(titulo, votos_dict)

    def plotar(self, titulo, votos_dict):
        ax = self.figure.add_subplot(111)
        ax.clear()

        if votos_dict:
            nomes = list(votos_dict.keys())
            quantidades = list(votos_dict.values())
            cores = ['#3498db', '#2ecc71', '#e74c3c', '#f1c40f', '#9b59b6']
            
            while len(cores) < len(nomes):
                cores += cores

            ax.bar(nomes, quantidades, color=cores[:len(nomes)])
            ax.set_ylabel('Votos')
            ax.set_title(titulo)
            
            ax.set_xticks(range(len(nomes)))
            ax.set_xticklabels(nomes, rotation=45, ha='right')
            
            self.figure.tight_layout()
            
        self.canvas.draw()

class UrnaApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Urna Eletrônica")
        self.setGeometry(100, 100, 500, 600)
        
        self.janelas_graficos = []
        
        self.setStyleSheet("""
            QMainWindow { background-color: #F5F5F5; }
            QPushButton { 
                padding: 12px; 
                font-size: 14px; 
                border-radius: 6px; 
                background-color: #2c3e50; 
                color: white; 
                margin-top: 5px;
            }
            QPushButton:hover { background-color: #34495e; }
            QPushButton:disabled { background-color: #bdc3c7; color: #7f8c8d; }
            QLabel { font-size: 14px; color: #333; }
        """)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)

        self.cargos_votados = {} 
        self.votos_data = {}      
        self.eleitor_atual = None
        self.titulo_eleitor = None
        self.cargo_index = 0
        
        self.configurar_menu()
        self.layout.addWidget(self.menu_widget)
        
        self.log_label = QLabel(carregar_ja_votaram())
        self.log_label.setStyleSheet("font-size: 10px; color: gray; margin-top: 20px;")
        self.layout.addWidget(self.log_label)

    def configurar_menu(self):
        self.menu_widget = QWidget()
        layout = QVBoxLayout(self.menu_widget)
        
        layout.addWidget(QLabel("<h2>MENU DO MESÁRIO</h2>"))
        layout.addWidget(QLabel("Siga a ordem das opções:"))
        
        self.btn_cand = QPushButton("1 - Ler arquivo de candidatos")
        self.btn_cand.clicked.connect(self.ler_candidatos_gui)
        layout.addWidget(self.btn_cand)

        self.btn_eleitor = QPushButton("2 - Ler arquivo de eleitores")
        self.btn_eleitor.clicked.connect(self.ler_eleitores_gui)
        layout.addWidget(self.btn_eleitor)

        layout.addWidget(QLabel("<hr>"))

        self.btn_votar = QPushButton("3 - Iniciar votação")
        self.btn_votar.clicked.connect(self.iniciar_votacao_input)
        self.btn_votar.setEnabled(False)
        layout.addWidget(self.btn_votar)

        self.btn_apurar = QPushButton("4 - Apurar votos")
        self.btn_apurar.clicked.connect(self.acao_apurar)
        self.btn_apurar.setEnabled(False)
        layout.addWidget(self.btn_apurar)
        
        self.btn_mostrar = QPushButton("5 - Mostrar resultados")
        self.btn_mostrar.clicked.connect(self.acao_mostrar)
        self.btn_mostrar.setEnabled(False)
        layout.addWidget(self.btn_mostrar)
        
        layout.addWidget(QLabel("<hr>"))

        self.btn_sair = QPushButton("6 - Fechar programa")
        self.btn_sair.clicked.connect(self.close)
        self.btn_sair.setStyleSheet("background-color: #c0392b;")
        layout.addWidget(self.btn_sair)

    def verificar_status_botoes(self):
        if len(candidatos) > 0 and len(eleitores) > 0:
            self.btn_votar.setEnabled(True)
            self.btn_apurar.setEnabled(True)
            self.btn_mostrar.setEnabled(True)
            self.btn_votar.setStyleSheet("background-color: #27ae60;")
        else:
            self.btn_votar.setEnabled(False)
            self.btn_apurar.setEnabled(False)
            self.btn_mostrar.setEnabled(False)

    def ler_candidatos_gui(self):
        global candidatos
        nome_arquivo = "candidatos.txt"
        try:
            with open(nome_arquivo, 'r', encoding='utf-8') as f:
                candidatos.clear()
                for linha in f:
                    dados = [item.strip() for item in linha.split(',')]
                    if len(dados) == 5:
                        candidato = {'nome': dados[0], 'numero': dados[1], 'partido': dados[2],
                                     'estado': dados[3].upper(), 'cargo': dados[4].upper()}
                        candidatos.append(candidato)
            QMessageBox.information(self, "Sucesso", f"✅ {len(candidatos)} candidatos carregados.")
            self.verificar_status_botoes()
        except FileNotFoundError:
            QMessageBox.critical(self, "Erro", f"❌ Arquivo '{nome_arquivo}' não encontrado.")
        
    def ler_eleitores_gui(self):
        global eleitores
        nome_arquivo = "eleitores.txt"
        try:
            with open(nome_arquivo, 'r', encoding='utf-8') as f:
                eleitores.clear()
                for linha in f:
                    dados = [item.strip() for item in linha.split(',')]
                    if len(dados) == 5:
                        eleitores[dados[2]] = {'nome': dados[0], 'rg': dados[1], 'municipio': dados[3],
                                               'estado': dados[4].upper()}
            QMessageBox.information(self, "Sucesso", f"✅ {len(eleitores)} eleitores carregados.")
            self.verificar_status_botoes()
        except FileNotFoundError:
            QMessageBox.critical(self, "Erro", f"❌ Arquivo '{nome_arquivo}' não encontrado.")

    def iniciar_votacao_input(self):
        global UF_URNA
        
        if not UF_URNA:
            uf_urna, ok = QInputDialog.getText(self, 'Configuração', 'Informe a UF desta Urna (ex: MG):')
            if not ok or not uf_urna: return
            UF_URNA = uf_urna.upper().strip()

        titulo, ok = QInputDialog.getText(self, 'Liberação', 'Informe o Título de Eleitor:')
        if not ok or not titulo: return

        eleitor = eleitores.get(titulo)
        if not eleitor:
            QMessageBox.critical(self, "Erro", "Eleitor não encontrado no cadastro!")
            return

        if titulo in ja_votaram:
            QMessageBox.critical(self, "Bloqueado", f"❌ O eleitor {eleitor['nome']} JÁ VOTOU.")
            return

        self.eleitor_atual = eleitor
        self.titulo_eleitor = titulo
        self.votos_data = {'UF_URNA': UF_URNA}
        self.cargo_index = 0
        
        self.menu_widget.hide()
        self.tela_votacao()

    def tela_votacao(self):
        self.current_widget = QWidget()
        self.current_widget.setStyleSheet("background-color: #ecf0f1; border: 1px solid #bdc3c7;")
        layout = QGridLayout(self.current_widget)

        self.cargo_label = QLabel()
        self.cargo_label.setFont(QFont('Arial', 18, QFont.Weight.Bold))
        self.cargo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.cargo_label, 0, 0, 1, 2)
        
        lbl_eleitor = QLabel(f"Eleitor: {self.eleitor_atual['nome']} | UF: {self.eleitor_atual['estado']}")
        lbl_eleitor.setStyleSheet("font-size: 12px; color: #555;")
        layout.addWidget(lbl_eleitor, 1, 0, 1, 2, Qt.AlignmentFlag.AlignCenter)
        
        self.cand_label = QLabel("Digite o número do candidato.")
        self.cand_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cand_label.setStyleSheet("color: #2c3e50; min-height: 40px; font-weight: bold;")
        layout.addWidget(self.cand_label, 2, 0, 1, 2)

        self.voto_entry = QLineEdit()
        self.voto_entry.setFont(QFont('Arial', 24, QFont.Weight.Bold))
        self.voto_entry.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.voto_entry.setMaxLength(CARGOS_INFO[ORDEM_VOTACAO[self.cargo_index]]['digitos'])
        self.voto_entry.textChanged.connect(self.atualizar_nome_candidato_tela)
        layout.addWidget(self.voto_entry, 3, 0, 1, 2)
        
        btn_branco = QPushButton("BRANCO")
        btn_branco.clicked.connect(lambda: self.registrar_voto('B'))
        btn_branco.setStyleSheet("background-color: #ecf0f1; color: black; border: 1px solid gray;")
        layout.addWidget(btn_branco, 4, 0)
        
        btn_corrige = QPushButton("CORRIGE")
        btn_corrige.clicked.connect(self.voto_entry.clear)
        btn_corrige.setStyleSheet("background-color: #e67e22;")
        layout.addWidget(btn_corrige, 4, 1)

        btn_confirma = QPushButton("CONFIRMA")
        btn_confirma.clicked.connect(lambda: self.registrar_voto(self.voto_entry.text()))
        btn_confirma.setStyleSheet("background-color: #2ecc71; font-size: 16px; min-height: 45px;")
        layout.addWidget(btn_confirma, 5, 0, 1, 2)

        self.centralWidget().layout().addWidget(self.current_widget)
        self.atualizar_interface_cargo()

    def atualizar_nome_candidato_tela(self):
        entrada = self.voto_entry.text().strip()
        codigo_cargo = ORDEM_VOTACAO[self.cargo_index]
        
        if not entrada:
            self.cand_label.setText("Digite o número...")
            return

        cand = buscar_candidato(entrada, codigo_cargo, self.votos_data['UF_URNA'])
        if cand:
            self.cand_label.setText(f"{cand['nome']} ({cand['partido']})")
            self.cand_label.setStyleSheet("color: #2980b9; font-weight: bold; font-size: 16px;")
        else:
            if len(entrada) == CARGOS_INFO[codigo_cargo]['digitos']:
                self.cand_label.setText("VOTO NULO")
                self.cand_label.setStyleSheet("color: #c0392b; font-weight: bold; font-size: 16px;")
            else:
                self.cand_label.setText("...")

    def registrar_voto(self, entrada_voto):
        entrada = entrada_voto.strip().upper()
        codigo_cargo = ORDEM_VOTACAO[self.cargo_index]
        digitos_esperados = CARGOS_INFO[codigo_cargo]['digitos']

        if entrada != 'B' and len(entrada) != digitos_esperados:
             QMessageBox.warning(self, "Atenção", f"O número deve ter {digitos_esperados} dígitos.")
             return
        
        voto_registrado = None
        if entrada == 'B':
            voto_registrado = 'B'
        else:
            cand = buscar_candidato(entrada, codigo_cargo, self.votos_data['UF_URNA'])
            voto_registrado = cand['numero'] if cand else 'N'
        
        self.votos_data[codigo_cargo] = voto_registrado
        self.cargo_index += 1
        
        if self.cargo_index < len(ORDEM_VOTACAO):
            self.atualizar_interface_cargo()
            self.voto_entry.clear()
            self.voto_entry.setFocus()
        else:
            self.finalizar_voto_eleitor()

    def atualizar_interface_cargo(self):
        codigo_cargo = ORDEM_VOTACAO[self.cargo_index]
        info = CARGOS_INFO[codigo_cargo]
        self.cargo_label.setText(f"{info['nome']}")
        self.voto_entry.setMaxLength(info['digitos'])
        self.cand_label.setText("Digite o número...")

    def finalizar_voto_eleitor(self):
        resp = QMessageBox.question(self, "Fim", "Confirma o encerramento da votação?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if resp == QMessageBox.StandardButton.Yes:
            try:
                with open(ARQUIVO_VOTOS, 'ab') as f:
                    pickle.dump(self.votos_data, f)
                
                salvar_ja_votou(self.titulo_eleitor)
                
                QMessageBox.information(self, "FIM", "Voto computado com sucesso!")
                
                self.centralWidget().layout().removeWidget(self.current_widget)
                self.current_widget.deleteLater()
                self.menu_widget.show()
                self.log_label.setText(f"Último eleitor: {self.eleitor_atual['nome']}")
                
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Erro crítico ao salvar: {e}")
        else:
             self.centralWidget().layout().removeWidget(self.current_widget)
             self.current_widget.deleteLater()
             self.menu_widget.show()
             QMessageBox.warning(self, "Cancelado", "Votação cancelada.")

    def acao_apurar(self):
        global resultados_apurados, total_votos_apurados
        
        if not os.path.exists(ARQUIVO_VOTOS):
            QMessageBox.warning(self, "Aviso", "Nenhum voto foi registrado ainda.")
            return

        resultados = {cargo: {} for cargo in ORDEM_VOTACAO}
        total_votos = 0

        try:
            with open(ARQUIVO_VOTOS, 'rb') as f:
                while True:
                    try:
                        voto = pickle.load(f)
                        total_votos += 1
                        
                        for cargo in ORDEM_VOTACAO:
                            escolha = voto[cargo]
                            
                            if escolha == 'B': 
                                chave = 'Votos em Branco'
                            elif escolha == 'N': 
                                chave = 'Votos Nulos'
                            else:
                                cand = buscar_candidato(escolha, cargo, voto['UF_URNA'])
                                if cand:
                                    chave = f"{cand['nome']} ({cand['partido']})"
                                else:
                                    chave = f"Nulo (Nº {escolha})"

                            resultados[cargo][chave] = resultados[cargo].get(chave, 0) + 1
                            
                    except EOFError:
                        break
                        
            resultados_apurados = resultados
            total_votos_apurados = total_votos
            
            self.gerar_arquivo_boletim(resultados, total_votos)
            
            QMessageBox.information(self, "Apuração", "✅ Apuração concluída com sucesso!\nBoletim de Urna gerado.")
            
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Falha na apuração: {e}")

    def gerar_arquivo_boletim(self, resultados, total):
        texto = "=== BOLETIM DE URNA ===\n"
        texto += f"Total de Eleitores que compareceram: {total}\n\n"

        for cargo in ORDEM_VOTACAO:
            nome_cargo = CARGOS_INFO[cargo]['nome']
            texto += f"--- {nome_cargo} ---\n"
            dic_votos = resultados[cargo]
            
            votos_ordenados = sorted(dic_votos.items(), key=lambda item: item[1], reverse=True)
            
            for nome, qtd in votos_ordenados:
                perc = (qtd / total * 100) if total > 0 else 0
                texto += f"{nome}: {qtd} votos ({perc:.2f}%)\n"
            texto += "\n"

        with open('boletim.txt', 'w', encoding='utf-8') as f:
            f.write(texto)

    def acao_mostrar(self):
        if not os.path.exists('boletim.txt') or resultados_apurados is None:
            QMessageBox.warning(self, "Aviso", "É necessário realizar a APURAÇÃO (Opção 4) primeiro.")
            return

        try:
            with open('boletim.txt', 'r', encoding='utf-8') as f:
                conteudo = f.read()
            
            self.janela_boletim = QWidget()
            self.janela_boletim.setWindowTitle("Boletim de Urna (Texto)")
            self.janela_boletim.setGeometry(200, 200, 500, 600)
            layout = QVBoxLayout(self.janela_boletim)
            txt = QTextEdit()
            txt.setText(conteudo)
            txt.setReadOnly(True)
            txt.setFont(QFont("Courier New", 10))
            layout.addWidget(txt)
            self.janela_boletim.show()

        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Erro ao ler boletim: {e}")

        self.janelas_graficos.clear()
        for cargo in ORDEM_VOTACAO:
            dic_votos = resultados_apurados[cargo]
            if dic_votos:
                votos_ordenados = dict(sorted(dic_votos.items(), key=lambda item: item[1], reverse=True))
                nome_cargo = CARGOS_INFO[cargo]['nome']
                janela = JanelaGrafico(f"Gráfico - {nome_cargo}", votos_ordenados)
                self.janelas_graficos.append(janela)
                janela.show()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = UrnaApp()
    ex.show()
    sys.exit(app.exec())