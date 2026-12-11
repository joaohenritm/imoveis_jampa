"""Configurações do projeto: caminhos, limites de limpeza e ajustes da coleta."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = RAIZ / "dados"
PASTA_RELATORIOS = RAIZ / "relatorios"
ARQUIVO_BANCO = PASTA_DADOS / "imoveis.db"

CIDADE = "João Pessoa"
UF = "PB"

# Pausa entre requisições (segundos), para não sobrecarregar os sites.
PAUSA_MIN = 1.2
PAUSA_MAX = 2.5

# Tipos que entram nas médias do relatório (os demais ficam só no banco).
TIPOS_RESIDENCIAIS = ["apartamento", "casa", "cobertura", "kitnet/flat"]

# Faixas plausíveis: anúncios fora delas são tratados como erro de digitação
# (ex.: aluguel anunciado como venda, área em hectares) e saem das médias.
LIMITES = {
    "venda": {"preco": (40_000, 40_000_000), "area": (15, 2_000), "m2": (800, 40_000)},
    "aluguel": {"preco": (300, 80_000), "area": (15, 2_000), "m2": (5, 300)},
}

# Bairros com menos anúncios que isso aparecem no banco, mas não no ranking do relatório.
MIN_ANUNCIOS_BAIRRO = 5

# Agrupamento dos 64 bairros oficiais (IBGE) em regiões. É uma divisão prática,
# não oficial: ajuste à vontade. Bairro fora da lista cai em "Outros".
REGIOES = {
    "Orla": ["Bessa", "Jardim Oceania", "Aeroclube", "Manaíra", "Tambaú", "Cabo Branco"],
    "Leste": ["Altiplano Cabo Branco", "João Agripino", "São José", "Tambauzinho", "Miramar",
              "Brisamar", "Expedicionários", "Pedro Gondim", "Estados"],
    "Litoral Sul": ["Ponta do Seixas", "Penha", "Portal do Sol", "Costa do Sol", "Barra de Gramame"],
    "Centro e Norte": ["Centro", "Varadouro", "Tambiá", "Roger", "Torre", "Treze de Maio", "Jaguaribe",
                       "Ipês", "Mandacaru", "Padre Zé", "Alto do Céu", "Trincheiras", "Ilha do Bispo"],
    "Sul": ["Bancários", "Jardim Cidade Universitária", "Castelo Branco", "Anatólia", "Jardim São Paulo",
            "Água Fria", "José Américo de Almeida", "Mangabeira", "Valentina de Figueiredo",
            "Cidade dos Colibris", "Ernesto Geisel", "João Paulo II", "Paratibe", "Muçumagro",
            "Costa e Silva", "Planalto da Boa Esperança", "Cuiá", "Gramame"],
    "Oeste": ["Cruz das Armas", "Oitizeiro", "Cristo Redentor", "Funcionários", "Ernani Sátiro",
              "Jardim Veneza", "Bairro das Indústrias", "Distrito Industrial", "Alto do Mateus", "Grotão",
              "Mumbaba", "Varjão", "Mussuré"],
}

# Grafias diferentes para o mesmo bairro (chave já sem acento e em minúsculas).
ALIASES_BAIRRO = {
    "altiplano": "Altiplano Cabo Branco",
    "altiplano cabo branco": "Altiplano Cabo Branco",
    "cabo branco": "Cabo Branco",
    "jardim oceania": "Jardim Oceania",
    "bessa": "Bessa",
    "manaira": "Manaíra",
    "tambau": "Tambaú",
    "tambauzinho": "Tambauzinho",
    "miramar": "Miramar",
    "bancarios": "Bancários",
    "agua fria": "Água Fria",
    "jose americo de almeida": "José Américo de Almeida",
    "jose americo": "José Américo de Almeida",
    "joao paulo ii": "João Paulo II",
    "mangabeira": "Mangabeira",
    "cristo redentor": "Cristo Redentor",
    "valentina de figueiredo": "Valentina de Figueiredo",
    "valentina": "Valentina de Figueiredo",
    "torre": "Torre",
    "estados": "Estados",
    "brisamar": "Brisamar",
    "expedicionarios": "Expedicionários",
    "treze de maio": "Treze de Maio",
    "13 de maio": "Treze de Maio",
    "joao agripino": "João Agripino",
    "aeroclube": "Aeroclube",
    "portal do sol": "Portal do Sol",
    "ponta do seixas": "Ponta do Seixas",
    "penha": "Penha",
    "seixas": "Seixas",
    "costa do sol": "Costa do Sol",
    "gramame": "Gramame",
    "planalto da boa esperanca": "Planalto da Boa Esperança",
    "planalto boa esperanca": "Planalto da Boa Esperança",
    "ernani satiro": "Ernani Sátiro",
    "mandacaru": "Mandacaru",
    "sao jose": "São José",
    "varjao": "Varjão",
    "rangel": "Varjão",  # Rangel é o nome popular do Varjão
    "geisel": "Ernesto Geisel",
    "ernesto geisel": "Ernesto Geisel",
    "castelo branco": "Castelo Branco",
    "jardim cidade universitaria": "Jardim Cidade Universitária",
    "anatolia": "Anatólia",
    "jardim sao paulo": "Jardim São Paulo",
    "jaguaribe": "Jaguaribe",
    "centro": "Centro",
    "varadouro": "Varadouro",
    "tambia": "Tambiá",
    "pedro gondim": "Pedro Gondim",
    "funcionarios": "Funcionários",
    "jardim luna": "Jardim Luna",
    "cuia": "Cuiá",
    "paratibe": "Paratibe",
    "muçumagro": "Muçumagro",
    "mucumagro": "Muçumagro",
    "oitizeiro": "Oitizeiro",
    "cruz das armas": "Cruz das Armas",
    "alto do ceu": "Alto do Céu",
    "mandacaru": "Mandacaru",
    "ipes": "Ipês",
    "bairro dos ipes": "Ipês",
    "roger": "Roger",
    "tibiri": "Tibiri",
    "distrito industrial": "Distrito Industrial",
    "mussure": "Mussuré",
    "grotao": "Grotão",
    "jardim veneza": "Jardim Veneza",
    "costa e silva": "Costa e Silva",
    "cidade dos colibris": "Cidade dos Colibris",
    "colibris": "Cidade dos Colibris",
    "jardim planalto": "Jardim Planalto",
    "bairro das industrias": "Bairro das Indústrias",
    "industrias": "Bairro das Indústrias",
    "alto do mateus": "Alto do Mateus",
    "trincheiras": "Trincheiras",
    "ilha do bispo": "Ilha do Bispo",
    "padre ze": "Padre Zé",
    "barra de gramame": "Barra de Gramame",
    "mumbaba": "Mumbaba",
}
