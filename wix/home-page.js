// Wix Velo - codigo da pagina Home
// Ajuste os IDs dos elementos no editor Wix:
// - Repeater: #repeaterMaisVendidos
// - Imagem dentro do repeater: #imgProduto
// - Titulo dentro do repeater: #txtTitulo
// - Preco dentro do repeater: #txtPreco
// - Botao dentro do repeater: #btnComprar
// - Vendas dentro do repeater: #txtVendas
// - Nota dentro do repeater: #txtNota
//
// Em producao, troque API_BASE para a URL publica da sua API.

import wixLocation from "wix-location";

const API_BASE = "http://127.0.0.1:8000";

$w.onReady(async function () {
  try {
    const response = await fetch(`${API_BASE}/api/v1/frontend/cards?limit=12`);
    if (!response.ok) throw new Error("Falha ao carregar produtos");

    const products = await response.json();
    $w("#repeaterMaisVendidos").data = products;

    $w("#repeaterMaisVendidos").onItemReady(($item, itemData) => {
      $item("#imgProduto").src = itemData.image_url || "";
      $item("#txtTitulo").text = itemData.title || "Produto";
      $item("#txtPreco").text = `R$ ${Number(itemData.price_brl || 0).toFixed(2)}`;
      $item("#txtVendas").text = `${itemData.monthly_sales || 0} vendas`;
      $item("#txtNota").text = `Nota ${Number(itemData.rating || 0).toFixed(1)}`;

      $item("#btnComprar").onClick(() => {
        if (itemData.product_url) wixLocation.to(itemData.product_url);
      });
    });
  } catch (error) {
    console.error("Erro ao renderizar mais vendidos:", error);
  }
});
