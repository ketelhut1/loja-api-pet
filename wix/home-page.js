// Wix Velo - pagina Home
// IDs esperados no editor Wix:
// - Repeater: #repeaterMaisVendidos
// - Imagem: #imgProduto
// - Titulo: #txtTitulo
// - Preco: #txtPreco
// - Botao: #btnComprar
// - Vendas: #txtVendas
// - Nota: #txtNota
//
// Modelo de negocio:
// - Mostra custo vindo da API com margem de 60%
// - Botao abre produto na sua Wix (nao no AliExpress)

import wixLocation from "wix-location";

const API_BASE = "https://loja-api-pet.onrender.com";
// Mapeie cada ID da API para a URL interna do produto na sua Wix.
// Exemplo de URL interna: "/product-page/nome-do-produto"
const WIX_PRODUCT_LINKS = {
  "ali-cat-001": "/product-page/brinquedo-interativo-laser-para-gatos",
  "ali-cat-002": "/product-page/fonte-de-agua-automatica-2l-para-gatos",
  "ali-cat-003": "/product-page/escova-removedora-de-pelos-para-gatos",
  "ali-cat-004": "/product-page/arranhador-de-parede-com-catnip",
  "ali-cat-005": "/product-page/comedouro-automatico-com-timer",
  "ali-cat-006": "/product-page/cama-donut-macia-anti-ansiedade"
};

function formatBRL(value) {
  return Number(value || 0).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL"
  });
}

$w.onReady(async function () {
  try {
    const response = await fetch(`${API_BASE}/api/v1/frontend/cards?limit=12`);
    if (!response.ok) throw new Error("Falha ao carregar produtos");

    const products = await response.json();
    $w("#repeaterMaisVendidos").data = products;

    $w("#repeaterMaisVendidos").onItemReady(($item, itemData) => {
      const custoFallback = Number(itemData.price_brl || 0);
      const precoVenda = Number(itemData.sale_price_brl || (custoFallback * 1.6));
      const wixProductLink = WIX_PRODUCT_LINKS[itemData.id];

      $item("#imgProduto").src = itemData.image_url || "";
      $item("#txtTitulo").text = itemData.title || "Produto";
      $item("#txtPreco").text = formatBRL(precoVenda);
      $item("#txtVendas").text = `${itemData.monthly_sales || 0} vendas`;
      $item("#txtNota").text = `Nota ${Number(itemData.rating || 0).toFixed(1)}`;

      // Venda interna Wix: se nao houver link interno mapeado, desativa o botao.
      $item("#btnComprar").onClick(() => {
        if (wixProductLink) {
          wixLocation.to(wixProductLink);
        }
      });

      if (!wixProductLink) {
        $item("#btnComprar").disable();
        $item("#btnComprar").label = "Em breve";
      } else {
        $item("#btnComprar").enable();
        $item("#btnComprar").label = "Comprar";
      }
    });
  } catch (error) {
    console.error("Erro ao renderizar mais vendidos:", error);
  }
});
