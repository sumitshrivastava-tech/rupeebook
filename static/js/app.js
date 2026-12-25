let categoryChart = null;
let transactionsCache = [];

function formatCurrency(val) {
  return "₹" + Number(val || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function animateValue(el, targetValue, duration = 450) {
  const $el = $(el);
  const startValue = Number($el.data("val")) || 0;
  const endValue = Number(targetValue) || 0;
  const startTime = performance.now();

  function step(now) {
    const progress = Math.min((now - startTime) / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    const current = startValue + (endValue - startValue) * eased;
    $el.text(formatCurrency(current));
    if (progress < 1) {
      requestAnimationFrame(step);
    } else {
      $el.data("val", endValue);
      $el.text(formatCurrency(endValue));
    }
  }
  requestAnimationFrame(step);
}

function getFilterParams() {
  const params = new URLSearchParams();
  const month = $("#filterMonth").val();
  const type = $("#filterType").val();
  const categoryId = $("#filterCategory").val();

  if (month) params.set("month", month);
  if (type) params.set("type", type);
  if (categoryId) params.set("category_id", categoryId);
  return params;
}

function updateExportLink() {
  const params = getFilterParams();
  const href = "/api/export?" + params.toString();
  $("#exportCsvBtn, #footerExportBtn").attr("href", href);
}

async function loadCategories() {
  const res = await fetch("/api/categories");
  const categories = await res.json();

  const filterSelect = $("#filterCategory");
  const formSelect = $("#txCategory");
  filterSelect.find("option:not(:first)").remove();
  formSelect.empty();

  categories.forEach((cat) => {
    filterSelect.append(`<option value="${cat.id}">${cat.name}</option>`);
    formSelect.append(`<option value="${cat.id}">${cat.name}</option>`);
  });
}

async function loadTransactions() {
  const params = getFilterParams();
  updateExportLink();

  const res = await fetch("/api/transactions?" + params.toString());
  const rows = await res.json();
  transactionsCache = rows;
  const tbody = $("#txTableBody");
  tbody.empty();

  if (rows.length === 0) {
    tbody.append('<tr><td colspan="6" class="text-center text-muted py-4">No transactions found.</td></tr>');
    return;
  }

  rows.forEach((tx) => {
    let badgeClass = "bg-danger";
    let sign = "-";
    if (tx.type === "income") {
      badgeClass = "bg-success";
      sign = "+";
    } else if (tx.type === "investment") {
      badgeClass = "bg-info text-dark";
      sign = "";
    }

    tbody.append(`
      <tr>
        <td class="text-nowrap">${tx.tx_date}</td>
        <td>
          <div class="fw-medium">${tx.title}</div>
          ${tx.notes ? `<small class="text-muted">${tx.notes}</small>` : ""}
        </td>
        <td>${tx.category_name}</td>
        <td><span class="badge ${badgeClass} text-capitalize">${tx.type}</span></td>
        <td class="text-end fw-semibold text-nowrap">${sign}${formatCurrency(tx.amount)}</td>
        <td class="text-center text-nowrap">
          <div class="btn-group btn-group-sm" role="group">
            <button class="btn btn-outline-primary edit-btn" data-id="${tx.id}">Edit</button>
            <button class="btn btn-outline-danger delete-btn" data-id="${tx.id}">Delete</button>
          </div>
        </td>
      </tr>
    `);
  });

  applyLiveSearch();
}

async function loadSummary() {
  const month = $("#filterMonth").val();
  const url = month ? `/api/summary?month=${encodeURIComponent(month)}` : "/api/summary";
  const res = await fetch(url);
  const data = await res.json();

  animateValue("#totalIncome", data.total_income);
  animateValue("#totalExpense", data.total_expense);
  animateValue("#totalInvestment", data.total_investment);
  animateValue("#netBalance", data.balance);

  const alertContainer = $("#alertContainer");
  alertContainer.empty();
  data.alerts.forEach((a) => {
    alertContainer.append(`
      <div class="alert alert-warning ch-alert alert-dismissible fade show py-2" role="alert">
        <strong>Budget Alert:</strong> ${a.category} spent ${formatCurrency(a.spent)}
        (limit: ${formatCurrency(a.budget)}).
        <button type="button" class="btn-close py-2" data-bs-dismiss="alert"></button>
      </div>
    `);
  });

  renderChart(data.categories);
}

function renderChart(categories) {
  const chartItems = categories
    .map((c) => ({
      label: c.category,
      total: Number(c.spent || 0) + Number(c.invested || 0),
    }))
    .filter((item) => item.total > 0);

  const canvas = document.getElementById("categoryChart");
  const emptyMsg = $("#chartEmpty");

  if (chartItems.length === 0) {
    emptyMsg.removeClass("d-none");
    if (categoryChart) {
      categoryChart.destroy();
      categoryChart = null;
    }
    return;
  }

  emptyMsg.addClass("d-none");
  const labels = chartItems.map((i) => i.label);
  const values = chartItems.map((i) => i.total);

  if (categoryChart) categoryChart.destroy();

  categoryChart = new Chart(canvas, {
    type: "doughnut",
    data: {
      labels,
      datasets: [
        {
          data: values,
          backgroundColor: ["#0d6efd", "#dc3545", "#f59e0b", "#198754", "#0dcaf0", "#6f42c1", "#fd7e14"],
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
    },
  });
}

function applyLiveSearch() {
  const term = $("#searchInput").val().toLowerCase().trim();
  $("#txTableBody tr").each(function () {
    const text = $(this).text().toLowerCase();
    $(this).toggle(text.indexOf(term) > -1);
  });
}

function resetTxModalForAdd() {
  $("#txId").val("");
  $("#txModalTitle").text("Add Transaction");
  $("#txSubmitBtn").text("Save Transaction");
  $("#formError").addClass("d-none").text("");
  $("#txForm")[0].reset();
  $("#txDate").val(new Date().toISOString().split("T")[0]);
}

function updateBudgetTotals() {
  let spentSum = 0;
  let limitSum = 0;

  $("#budgetTableBody tr").each(function () {
    const spent = Number($(this).data("spent")) || 0;
    const limit = Number($(this).find(".budget-input").val()) || 0;
    spentSum += spent;
    limitSum += limit;
  });

  $("#budgetTotalSpent").text(formatCurrency(spentSum));
  $("#budgetTotalLimit").text(formatCurrency(limitSum));
}

async function openBudgetModal() {
  const month = $("#filterMonth").val() || new Date().toISOString().slice(0, 7);
  $("#budgetMonthLabel").text(month);
  $("#budgetError").addClass("d-none").text("");

  const res = await fetch(`/api/budgets?month=${encodeURIComponent(month)}`);
  const data = await res.json();
  const tbody = $("#budgetTableBody");
  tbody.empty();

  data.budgets.forEach((b) => {
    const spentVal = Number(b.spent || 0);
    tbody.append(`
      <tr data-cat-id="${b.category_id}" data-spent="${spentVal}">
        <td class="fw-medium">${b.category_name}</td>
        <td class="text-end text-muted">${formatCurrency(spentVal)}</td>
        <td>
          <input type="number" step="0.01" min="0" class="form-control form-control-sm budget-input"
                 value="${Number(b.budget_amount || 0)}" />
        </td>
      </tr>
    `);
  });

  updateBudgetTotals();
}

$(document).ready(async function () {
  $("#txDate").val(new Date().toISOString().split("T")[0]);

  await loadCategories();
  await loadTransactions();
  await loadSummary();

  $("#filterMonth, #filterType, #filterCategory").on("change", function () {
    loadTransactions();
    loadSummary();
  });
  $("#navMonthBadge").text($("#filterMonth").val() || "All Months");

  $("#searchInput").on("keyup", applyLiveSearch);

  $("#openAddTxBtn, #heroAddTxBtn").on("click", resetTxModalForAdd);

  $("#budgetModal").on("show.bs.modal", openBudgetModal);

  $(document).on("input", ".budget-input", updateBudgetTotals);

  $(document).on("click", ".edit-btn", function () {
    const id = Number($(this).data("id"));
    const tx = transactionsCache.find((item) => item.id === id);
    if (!tx) return;

    $("#txId").val(tx.id);
    $("#txModalTitle").text("Edit Transaction");
    $("#txSubmitBtn").text("Update Transaction");
    $("#formError").addClass("d-none").text("");

    $("#txTitle").val(tx.title);
    $("#txAmount").val(tx.amount);
    $("#txType").val(tx.type);
    if (tx.category_id) $("#txCategory").val(String(tx.category_id));
    $("#txDate").val(tx.tx_date);
    $("#txNotes").val(tx.notes || "");

    $("#resetFiltersBtn").on("click", function () {
    const currentMonth = new Date().toISOString().slice(0, 7);
    $("#filterMonth").val(currentMonth);
    $("#filterType").val("");
    $("#filterCategory").val("");
    $("#searchInput").val("");
    $("#navMonthBadge").text(currentMonth);
    loadTransactions();
    loadSummary();
  });

    bootstrap.Modal.getOrCreateInstance(document.getElementById("txModal")).show();
  });

  $("#txForm").on("submit", async function (e) {
    e.preventDefault();
    $("#formError").addClass("d-none").text("");

    const txId = $("#txId").val();
    const payload = {
      title: $("#txTitle").val().trim(),
      amount: $("#txAmount").val(),
      type: $("#txType").val(),
      category_id: $("#txCategory").val(),
      tx_date: $("#txDate").val(),
      notes: $("#txNotes").val().trim(),
    };

    const url = txId ? `/api/transactions/${txId}` : "/api/transactions";
    const method = txId ? "PUT" : "POST";

    const res = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json();
      $("#formError").removeClass("d-none").text(err.error || "Could not save transaction.");
      return;
    }

    resetTxModalForAdd();
    bootstrap.Modal.getInstance(document.getElementById("txModal")).hide();

    await loadTransactions();
    await loadSummary();
  });

  $("#budgetForm").on("submit", async function (e) {
    e.preventDefault();
    $("#budgetError").addClass("d-none").text("");

    const month = $("#filterMonth").val() || new Date().toISOString().slice(0, 7);
    const budgets = [];
    $("#budgetTableBody tr").each(function () {
      const catId = Number($(this).data("cat-id"));
      const amt = Number($(this).find(".budget-input").val());
      budgets.push({ category_id: catId, budget_amount: isNaN(amt) ? 0 : amt });
    });

    const res = await fetch("/api/budgets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ month, budgets }),
    });

    if (!res.ok) {
      const err = await res.json();
      $("#budgetError").removeClass("d-none").text(err.error || "Could not save budgets.");
      return;
    }

    bootstrap.Modal.getInstance(document.getElementById("budgetModal")).hide();
    await loadSummary();
  });

  $(document).on("click", ".delete-btn", async function () {
    const id = $(this).data("id");
    if (!confirm("Delete this transaction?")) return;

    const res = await fetch(`/api/transactions/${id}`, { method: "DELETE" });
    if (res.ok) {
      await loadTransactions();
      await loadSummary();
    }
  });
});