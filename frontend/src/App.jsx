
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Package,
  Building2,
  Truck,
  Heart,
  Users,
  PackageCheck,
  AlertCircle,
  Plus,
  RefreshCw,
  MapPin,
  Search,
  X,
  Edit,
  Trash2,
  CheckCircle,
  BrainCircuit,
  CalendarDays,
  TrendingUp,
  BarChart3,
} from "lucide-react";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const ITEMS = ["Blankets", "Winter Jackets", "Sweaters"];

function App() {
  const [inventory, setInventory] = useState({});
  const [requests, setRequests] = useState([]);
  const [deliveries, setDeliveries] = useState([]);
  const [points, setPoints] = useState([]);
  const [volunteers, setVolunteers] = useState([]);

  const [inventoryAlerts, setInventoryAlerts] = useState({
    total_items_monitored: 0,
    critical_items: 0,
    low_stock_items: 0,
    healthy_items: 0,
    alerts: [],
  });

  const [priorityQueue, setPriorityQueue] = useState([]);

  // AI demand forecasting state
  const [forecastResults, setForecastResults] = useState([]);
  const [forecastError, setForecastError] = useState("");
  const [forecastLoading, setForecastLoading] = useState(false);

  // AWS Lambda allocation intelligence state
  const [allocationData, setAllocationData] = useState(null);
  const [allocationLoading, setAllocationLoading] = useState(false);
  const [allocationError, setAllocationError] = useState("");


  const [shelter, setShelter] = useState("");
  const [item, setItem] = useState("Blankets");
  const [quantity, setQuantity] = useState(10);
  const [urgency, setUrgency] = useState("Normal");

  const [pointName, setPointName] = useState("");
  const [pointAddress, setPointAddress] = useState("");
  const [pointLat, setPointLat] = useState("");
  const [pointLng, setPointLng] = useState("");

  const [stockPoint, setStockPoint] = useState("");
  const [stockItem, setStockItem] = useState("Blankets");
  const [stockQuantity, setStockQuantity] = useState(50);

  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [matches, setMatches] = useState({});
  const [editingRequest, setEditingRequest] = useState(null);
  const [activeTab, setActiveTab] = useState("Dashboard");

  async function apiRequest(path, options = {}) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        ...(options.body
          ? { "Content-Type": "application/json" }
          : {}),
        ...options.headers,
      },
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      const detail = Array.isArray(data.detail)
        ? data.detail.map((error) => error.msg).join(", ")
        : data.detail;

      throw new Error(
        detail || data.error || `Request failed (${response.status})`
      );
    }

    return data;
  }

  async function loadData() {
    try {
      const results = await Promise.all([
        apiRequest("/inventory"),
        apiRequest("/requests"),
        apiRequest("/deliveries"),
        apiRequest("/collection-points"),
        apiRequest("/volunteers"),
        apiRequest("/inventory/alerts"),
        apiRequest("/requests/priority-queue"),

        // Forecast failure should not break the main dashboard.
        apiRequest("/forecast/demand").catch((error) => ({
          forecast_error: error.message,
        })),
      ]);

      setInventory(results[0]);
      setRequests(results[1]);
      setDeliveries(results[2]);
      setPoints(results[3]);
      setVolunteers(results[4]);

      setInventoryAlerts(results[5]);
      setPriorityQueue(results[6].priority_order || []);

      const forecastData = results[7];

      if (forecastData.forecast_error) {
        setForecastError(forecastData.forecast_error);
        setForecastResults([]);
      } else {
        setForecastResults(forecastData.forecast_results || []);
        setForecastError("");
      }

      if (!stockPoint && results[3].length > 0) {
        setStockPoint(String(results[3][0].id));
      }
    } catch (error) {
      setMessage(
        "Backend connection failed. Check that FastAPI is running on port 8000. " +
          error.message
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function runAction(action, successMessage) {
    setMessage("");

    try {
      await action();
      await loadData();
      setMessage(successMessage);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function refreshForecast() {
    setForecastLoading(true);
    setForecastError("");

    try {
      const data = await apiRequest("/forecast/demand");

      setForecastResults(data.forecast_results || []);
    } catch (error) {
      setForecastError(error.message);
    } finally {
      setForecastLoading(false);
    }
  }

  async function refreshAllocationRecommendations() {
    setAllocationLoading(true);
    setAllocationError("");

    try {
      const data = await apiRequest("/aws/relief-recommendations");
      setAllocationData(data);
    } catch (error) {
      setAllocationError(error.message);
    } finally {
      setAllocationLoading(false);
    }
  }

  useEffect(() => {
    refreshAllocationRecommendations();
  }, []);

  async function submitRequest(e) {
    e.preventDefault();

    await runAction(async () => {
      await apiRequest("/requests", {
        method: "POST",
        body: JSON.stringify({
          shelter: shelter.trim(),
          item,
          quantity: Number(quantity),
          urgency,
        }),
      });

      setShelter("");
      setQuantity(10);
      setUrgency("Normal");
    }, "Shelter request created successfully!");
  }

  async function createPoint(e) {
    e.preventDefault();

    await runAction(async () => {
      const data = {
        name: pointName.trim(),
        address: pointAddress.trim(),
      };

      if (pointLat !== "" && pointLng !== "") {
        data.latitude = Number(pointLat);
        data.longitude = Number(pointLng);
      }

      await apiRequest("/collection-points", {
        method: "POST",
        body: JSON.stringify(data),
      });

      setPointName("");
      setPointAddress("");
      setPointLat("");
      setPointLng("");
    }, "Collection point created successfully!");
  }

  async function addStock(e) {
    e.preventDefault();

    if (!stockPoint) {
      setMessage("Create a collection point first.");
      return;
    }

    await runAction(async () => {
      await apiRequest(`/collection-points/${stockPoint}/stock`, {
        method: "POST",
        body: JSON.stringify({
          item: stockItem,
          quantity: Number(stockQuantity),
        }),
      });
    }, "Stock added successfully!");
  }

  async function allocateRequest(id) {
    await runAction(
      () =>
        apiRequest(`/requests/${id}/allocate`, {
          method: "POST",
        }),
      "Inventory allocated successfully!"
    );
  }

  async function findMatches(id) {
    try {
      const data = await apiRequest(`/requests/${id}/matches`);

      setMatches((previous) => ({
        ...previous,
        [id]: data,
      }));
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function updateRequest(e) {
    e.preventDefault();

    if (!editingRequest) return;

    await runAction(async () => {
      await apiRequest(`/requests/${editingRequest.id}`, {
        method: "PUT",
        body: JSON.stringify({
          shelter: editingRequest.shelter,
          item: editingRequest.item,
          quantity: Number(editingRequest.quantity),
          urgency: editingRequest.urgency || "Normal",
        }),
      });

      setEditingRequest(null);
    }, "Request updated successfully!");
  }

  async function cancelRequest(id) {
    if (!window.confirm("Cancel this pending request?")) return;

    await runAction(
      () =>
        apiRequest(`/requests/${id}`, {
          method: "DELETE",
        }),
      "Request cancelled successfully!"
    );
  }

  async function claimDelivery(id) {
    const volunteer = window.prompt("Enter volunteer name:");

    if (!volunteer || !volunteer.trim()) return;

    await runAction(
      () =>
        apiRequest(`/deliveries/${id}/claim`, {
          method: "POST",
          body: JSON.stringify({
            volunteer: volunteer.trim(),
          }),
        }),
      "Delivery claimed successfully!"
    );
  }

  async function completeDelivery(id, volunteer) {
    if (!volunteer || !volunteer.trim()) {
      setMessage("Assigned volunteer information is missing.");
      return;
    }

    const confirmed = window.confirm(
      `Are you sure you want to complete delivery #${id} assigned to ${volunteer}?`
    );

    if (!confirmed) return;

    await runAction(
      () =>
        apiRequest(`/deliveries/${id}/complete`, {
          method: "POST",
          body: JSON.stringify({
            volunteer: volunteer.trim(),
          }),
        }),
      "Delivery completed successfully!"
    );
  }

  const totalStock = Object.values(inventory).reduce(
    (sum, value) => sum + Number(value || 0),
    0
  );

  const pendingRequests = requests.filter(
    (request) => request.status === "Pending"
  ).length;

  const activeVolunteers = volunteers.length;

  const completedDeliveries = deliveries.filter(
    (delivery) => delivery.status === "Completed"
  ).length;

  const navItems = [
    { name: "Dashboard", icon: LayoutDashboard },
    { name: "Inventory", icon: Package },
    { name: "Collection Points", icon: MapPin },
    { name: "Shelter Requests", icon: Building2 },
    { name: "Deliveries", icon: Truck },
    { name: "Volunteers", icon: Users },
  ];

  function navigate(name) {
    setActiveTab(name);

    const element = document.getElementById(
      name.toLowerCase().replaceAll(" ", "-")
    );

    element?.scrollIntoView({ behavior: "smooth" });
  }

  const shortageAlerts = inventoryAlerts.alerts || [];

  const unhealthyAlerts = shortageAlerts.filter(
    (alert) => alert.status !== "Healthy"
  );

  const availableForecasts = forecastResults.filter(
    (result) => result.status === "forecast_available"
  );

  const totalPredictedDemand = availableForecasts.reduce(
    (sum, result) =>
      sum +
      Number(
        result.total_predicted_demand ?? result.predicted_total_demand ?? 0
      ),
    0
  );

  return (
    <div className="min-h-screen bg-slate-100 flex text-slate-800">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-950 text-white p-6 hidden md:block shrink-0">
        <div className="flex items-center gap-3 mb-12">
          <div className="bg-emerald-500 p-2 rounded-xl">
            <Heart size={24} />
          </div>

          <div>
            <h1 className="text-xl font-bold">ReliefNet AI</h1>
            <p className="text-xs text-slate-400">
              Winter Relief Network
            </p>
          </div>
        </div>

        <nav className="space-y-2">
          {navItems.map(({ name, icon: Icon }) => (
            <button
              key={name}
              onClick={() => navigate(name)}
              className={`w-full flex items-center gap-3 p-3 rounded-xl text-left transition ${
                activeTab === name
                  ? "bg-emerald-600 text-white"
                  : "text-slate-300 hover:bg-slate-800"
              }`}
            >
              <Icon size={19} />
              {name}
            </button>
          ))}
        </nav>

        <div className="mt-16 p-4 bg-slate-900 rounded-xl">
          <Heart className="text-emerald-400 mb-2" />
          <p className="font-semibold text-sm">
            Every blanket matters.
          </p>
          <p className="text-xs text-slate-400 mt-1">
            Connecting warmth with those who need it.
          </p>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 p-5 md:p-10">
        <header className="flex flex-wrap justify-between items-center gap-4 mb-8">
          <div>
            <p className="text-sm text-slate-500">
              Winter Relief Management
            </p>
            <h2 className="text-3xl font-bold mt-1">
              {activeTab}
            </h2>
          </div>

          <div className="flex gap-3 items-center">
            <button
              type="button"
              onClick={async () => {
                setRefreshing(true);
                try {
                  await loadData();
                } finally {
                  setRefreshing(false);
                }
              }}
              disabled={refreshing}
              className="flex items-center gap-2 p-2 rounded-lg text-slate-600 cursor-pointer hover:bg-emerald-100 hover:text-emerald-700 active:scale-95 transition-colors focus:outline-none focus:ring-2 focus:ring-emerald-500 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <RefreshCw
                size={20}
                className={refreshing ? "animate-spin" : ""}
              />
              <span className="text-sm">Refresh</span>
            </button>

            <span className="bg-emerald-100 text-emerald-800 rounded-full px-4 py-2 text-sm">
              Admin
            </span>
          </div>
        </header>

        {message && (
          <div className="mb-6 p-4 rounded-xl bg-blue-50 border border-blue-100 text-blue-800 text-sm flex justify-between gap-3">
            <span>{message}</span>
            <button onClick={() => setMessage("")}>
              <X size={17} />
            </button>
          </div>
        )}

        {loading ? (
          <p className="text-slate-500">Loading dashboard...</p>
        ) : (
          <>
            {/* Dashboard Statistics */}
            <section
              id="dashboard"
              className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5 mb-8"
            >
              <StatCard
                title="Total Stock"
                value={totalStock.toLocaleString()}
                icon={<Package />}
              />

              <StatCard
                title="Pending Requests"
                value={pendingRequests}
                icon={<Building2 />}
              />

              <StatCard
                title="Registered Volunteers"
                value={activeVolunteers}
                icon={<Users />}
              />

              <StatCard
                title="Deliveries Completed"
                value={completedDeliveries}
                icon={<PackageCheck />}
              />
            </section>

            {/* AI Demand Forecast */}
            <section
              id="ai-demand-forecast"
              className="bg-white p-6 rounded-2xl shadow-sm mb-8"
            >
              <div className="flex flex-wrap justify-between items-center gap-4 mb-6">
                <div>
                  <div className="flex items-center gap-2">
                    <BrainCircuit className="text-emerald-600" size={25} />
                    <h3 className="text-xl font-bold">
                      AI Demand Forecast
                    </h3>
                  </div>

                  <p className="text-sm text-slate-500 mt-2">
                    AI-powered demand forecasting using Random Forest and cold-start estimation.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={refreshForecast}
                  disabled={forecastLoading}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-50 text-emerald-700 cursor-pointer hover:bg-emerald-100 active:scale-95 transition-colors focus:outline-none focus:ring-2 focus:ring-emerald-500 disabled:opacity-50 disabled:cursor-not-allowed text-sm font-semibold"
                >
                  <RefreshCw
                    size={16}
                    className={forecastLoading ? "animate-spin" : ""}
                  />
                  Refresh Forecast
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
                <div className="bg-slate-50 rounded-xl p-4">
                  <div className="flex items-center gap-2 text-slate-500 text-sm">
                    <BarChart3 size={17} />
                    Forecastable Items
                  </div>

                  <h3 className="text-2xl font-bold mt-2">
                    {availableForecasts.length} / {ITEMS.length}
                  </h3>
                </div>

                <div className="bg-slate-50 rounded-xl p-4">
                  <div className="flex items-center gap-2 text-slate-500 text-sm">
                    <TrendingUp size={17} />
                    Predicted Total Demand
                  </div>

                  <h3 className="text-2xl font-bold mt-2">
                    {totalPredictedDemand.toLocaleString()}
                  </h3>

                  <p className="text-xs text-slate-400 mt-1">
                    Units across available forecasts
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-4">
                  <div className="flex items-center gap-2 text-slate-500 text-sm">
                    <CalendarDays size={17} />
                    Prediction Period
                  </div>

                  <h3 className="text-2xl font-bold mt-2">
                    7 Days
                  </h3>
                </div>
              </div>

              {forecastError && (
                <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm mb-5">
                  <p className="font-semibold">
                    Forecast service unavailable
                  </p>
                  <p className="mt-1">{forecastError}</p>
                </div>
              )}

              {forecastLoading && (
                <div className="p-5 text-center text-slate-500">
                  <RefreshCw className="animate-spin mx-auto mb-2" />
                  Calculating demand forecasts...
                </div>
              )}

              {!forecastLoading && !forecastError && (
                <div className="space-y-5">
                  {ITEMS.map((name) => {
                    const result = forecastResults.find(
                      (forecast) => forecast.item === name
                    );

                    return (
                      <ForecastCard
                        key={name}
                        item={name}
                        result={result}
                      />
                    );
                  })}
                </div>
              )}

              <div className="mt-6 p-4 rounded-xl bg-blue-50 border border-blue-100">
                <div className="flex items-start gap-3">
                  <AlertCircle
                    size={19}
                    className="text-blue-600 shrink-0 mt-0.5"
                  />

                  <div>
                    <p className="font-semibold text-blue-900 text-sm">
                      About these predictions
                    </p>

                    <p className="text-xs text-blue-800 mt-1 leading-relaxed">
                      ReliefNet uses a Random Forest regression model
                      trained on recorded shelter requests. Forecasts
                      are experimental and depend on the availability
                      and quality of historical data. They should
                      support planning, not replace human decisions.
                    </p>
                  </div>
                </div>
              </div>
            </section>

            {/* AWS Lambda Allocation Intelligence */}
            <section
              id="ai-allocation-intelligence"
              className="bg-white p-6 rounded-2xl shadow-sm mb-8"
            >
              <div className="flex flex-wrap justify-between items-center gap-4 mb-6">
                <div>
                  <div className="flex items-center gap-2">
                    <BrainCircuit className="text-blue-600" size={25} />
                    <h3 className="text-xl font-bold">
                      AI Allocation Intelligence
                    </h3>
                  </div>
                  <p className="text-sm text-slate-500 mt-2">
                    {allocationData?.engine === "aws_lambda"
                      ? "AWS Lambda-powered recommendations for priority-based relief allocation."
                      : "In-process ReliefNet allocation engine recommendations for priority-based relief allocation."}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={refreshAllocationRecommendations}
                  disabled={allocationLoading}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-50 text-blue-700 cursor-pointer hover:bg-blue-100 active:scale-95 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-sm font-semibold"
                >
                  <RefreshCw
                    size={16}
                    className={allocationLoading ? "animate-spin" : ""}
                  />
                  Refresh Recommendations
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
                <div className="bg-slate-50 rounded-xl p-4">
                  <p className="text-sm text-slate-500">Pending Requests</p>
                  <h3 className="text-2xl font-bold mt-2">
                    {allocationData?.total_pending_requests ?? 0}
                  </h3>
                </div>

                <div className="bg-emerald-50 rounded-xl p-4">
                  <p className="text-sm text-emerald-700">Recommended</p>
                  <h3 className="text-2xl font-bold text-emerald-800 mt-2">
                    {allocationData?.recommended ?? 0}
                  </h3>
                </div>

                <div className="bg-amber-50 rounded-xl p-4">
                  <p className="text-sm text-amber-700">Insufficient Stock</p>
                  <h3 className="text-2xl font-bold text-amber-800 mt-2">
                    {allocationData?.insufficient_stock ?? 0}
                  </h3>
                </div>
              </div>

              {allocationError && (
                <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm mb-5">
                  <p className="font-semibold">
                    Allocation intelligence unavailable
                  </p>
                  <p className="mt-1">{allocationError}</p>
                  <p className="mt-2 text-xs">
                    Unable to load allocation recommendations right now. Please try refreshing.
                  </p>
                </div>
              )}

              {allocationLoading && (
                <div className="p-6 text-center text-slate-500">
                  <RefreshCw className="animate-spin mx-auto mb-2" />
                  Analysing requests and collection-point inventory...
                </div>
              )}

              {!allocationLoading && !allocationError && allocationData && (
                <div className="space-y-4">
                  {allocationData.recommendations?.length > 0 ? (
                    allocationData.recommendations.map((recommendation) => {
                      const point = recommendation.recommended_collection_point;
                      const urgencyStyles = {
                        Critical: "bg-red-100 text-red-800",
                        High: "bg-orange-100 text-orange-800",
                        Normal: "bg-blue-100 text-blue-800",
                        Low: "bg-slate-100 text-slate-700",
                      };

                      return (
                        <div
                          key={recommendation.request_id}
                          className="border border-slate-200 rounded-xl p-5"
                        >
                          <div className="flex flex-wrap justify-between items-start gap-3">
                            <div>
                              <h4 className="font-bold text-slate-800">
                                {recommendation.shelter}
                              </h4>
                              <p className="text-sm text-slate-500 mt-1">
                                {recommendation.item} · {recommendation.quantity} units
                              </p>
                            </div>

                            <div className="flex items-center gap-2">
                              <span
                                className={`px-3 py-1 rounded-full text-xs font-semibold ${
                                  urgencyStyles[recommendation.urgency] ||
                                  "bg-slate-100 text-slate-700"
                                }`}
                              >
                                {recommendation.urgency}
                              </span>
                              <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                                {recommendation.status}
                              </span>
                            </div>
                          </div>

                          {point && (
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-4">
                              <div className="bg-slate-50 rounded-lg p-3">
                                <p className="text-xs text-slate-500">
                                  Recommended Collection Point
                                </p>
                                <p className="font-semibold text-sm mt-1">
                                  {point.name}
                                </p>
                              </div>

                              <div className="bg-slate-50 rounded-lg p-3">
                                <p className="text-xs text-slate-500">
                                  Available Stock
                                </p>
                                <p className="font-semibold text-sm mt-1">
                                  {point.available_stock} units
                                </p>
                              </div>

                              <div className="bg-slate-50 rounded-lg p-3">
                                <p className="text-xs text-slate-500">
                                  Distance / Match Score
                                </p>
                                <p className="font-semibold text-sm mt-1">
                                  {point.distance_km != null
                                    ? `${point.distance_km} km`
                                    : "Location unavailable"}
                                  {" · "}
                                  {point.match_score != null
                                    ? `${(point.match_score * 100).toFixed(1)}% match`
                                    : "N/A"}
                                </p>
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })
                  ) : (
                    <div className="text-center p-6 bg-slate-50 rounded-xl text-slate-500 text-sm">
                      No pending requests currently need allocation.
                    </div>
                  )}

                  <p className="text-xs text-slate-400">
                    Recommendations are advisory. Inventory is changed only when an authorised allocation is completed.
                  </p>
                </div>
              )}
            </section>

            {/* Inventory Health */}
            <section className="bg-white p-6 rounded-2xl shadow-sm mb-8">
              <div className="flex justify-between items-center mb-5">
                <div>
                  <h3 className="text-xl font-bold">
                    Inventory Health
                  </h3>
                  <p className="text-sm text-slate-500 mt-1">
                    Stock monitoring across all collection points
                  </p>
                </div>

                <AlertCircle className="text-emerald-600" />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
                <div className="bg-emerald-50 p-5 rounded-xl">
                  <p className="text-sm text-emerald-700">
                    Healthy Items
                  </p>
                  <h3 className="text-3xl font-bold text-emerald-800 mt-2">
                    {inventoryAlerts.healthy_items}
                  </h3>
                </div>

                <div className="bg-amber-50 p-5 rounded-xl">
                  <p className="text-sm text-amber-700">
                    Low Stock Items
                  </p>
                  <h3 className="text-3xl font-bold text-amber-800 mt-2">
                    {inventoryAlerts.low_stock_items}
                  </h3>
                </div>

                <div className="bg-red-50 p-5 rounded-xl">
                  <p className="text-sm text-red-700">
                    Collection-Point Shortages
                  </p>
                  <h3 className="text-3xl font-bold text-red-800 mt-2">
                    {inventoryAlerts.critical_items}
                  </h3>
                  <p className="text-xs text-red-600 mt-1">
                    {inventoryAlerts.critical_items} collection-point stock shortages
                  </p>
                </div>
              </div>

              <h4 className="font-bold mb-3">
                Shortage Alerts
              </h4>

              <div className="space-y-3">
                {unhealthyAlerts.map((alert, index) => (
                  <div
                    key={`${alert.collection_point_id}-${alert.item}-${index}`}
                    className={`flex flex-wrap justify-between items-center gap-3 p-4 rounded-xl border ${
                      alert.status === "Critical"
                        ? "bg-red-50 border-red-200"
                        : "bg-amber-50 border-amber-200"
                    }`}
                  >
                    <div>
                      <p className="font-semibold">
                        {alert.item}
                      </p>
                      <p className="text-sm text-slate-500">
                        {alert.collection_point}
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-sm font-semibold">
                        {alert.available_stock} units
                      </span>

                      <span
                        className={`px-3 py-1 rounded-full text-xs font-bold ${
                          alert.status === "Critical"
                            ? "bg-red-200 text-red-800"
                            : "bg-amber-200 text-amber-800"
                        }`}
                      >
                        {alert.status}
                      </span>
                    </div>
                  </div>
                ))}

                {shortageAlerts.length === 0 && (
                  <p className="text-sm text-slate-500 bg-slate-50 p-4 rounded-xl">
                    No inventory monitoring data available.
                  </p>
                )}

                {shortageAlerts.length > 0 &&
                  unhealthyAlerts.length === 0 && (
                    <p className="text-sm text-emerald-700 bg-emerald-50 p-4 rounded-xl">
                      All collection points have sufficient inventory.
                    </p>
                  )}
              </div>
            </section>

            {/* Inventory Overview */}
            <section
              id="inventory"
              className="bg-white p-6 rounded-2xl shadow-sm mb-8"
            >
              <div className="flex flex-wrap justify-between gap-3 mb-6">
                <div>
                  <h3 className="text-xl font-bold">
                    Inventory Overview
                  </h3>
                  <p className="text-sm text-slate-500 mt-1">
                    Combined stock across all collection points
                  </p>
                </div>

                <Package className="text-emerald-600" />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
                {ITEMS.map((name) => {
                  const count = inventory[name] || 0;

                  return (
                    <div
                      key={name}
                      className="bg-slate-50 rounded-xl p-5"
                    >
                      <p className="text-sm text-slate-500">
                        {name}
                      </p>

                      <h3 className="text-3xl font-bold mt-2">
                        {count}
                      </h3>

                      <p className="text-xs text-slate-400 mt-1">
                        Available units
                      </p>

                      <div className="h-2 bg-slate-200 rounded-full mt-4">
                        <div
                          className="h-2 bg-emerald-500 rounded-full"
                          style={{
                            width: `${Math.min(
                              (count / 1000) * 100,
                              100
                            )}%`,
                          }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            {/* Request Priority Queue */}
            <section className="bg-white p-6 rounded-2xl shadow-sm mb-8">
              <div className="flex justify-between items-center mb-5">
                <div>
                  <h3 className="text-xl font-bold">
                    Request Priority Queue
                  </h3>
                  <p className="text-sm text-slate-500 mt-1">
                    Pending shelter requests ordered by urgency
                  </p>
                </div>

                <Building2 className="text-emerald-600" />
              </div>

              <div className="space-y-3">
                {priorityQueue.map((request, index) => (
                  <div
                    key={request.id}
                    className="flex flex-wrap justify-between items-center gap-3 p-4 bg-slate-50 rounded-xl border border-slate-100"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 flex items-center justify-center rounded-full bg-slate-200 font-bold">
                        {index + 1}
                      </div>

                      <div>
                        <p className="font-semibold">
                          {request.shelter}
                        </p>

                        <p className="text-sm text-slate-500">
                          {request.item} · {request.quantity} units
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <span
                        className={`px-3 py-1 rounded-full text-xs font-bold ${
                          request.urgency === "Critical"
                            ? "bg-red-100 text-red-700"
                            : request.urgency === "High"
                            ? "bg-orange-100 text-orange-700"
                            : request.urgency === "Normal"
                            ? "bg-blue-100 text-blue-700"
                            : "bg-slate-200 text-slate-700"
                        }`}
                      >
                        {request.urgency || "Normal"}
                      </span>

                      <button
                        onClick={() => allocateRequest(request.id)}
                        className="small-green"
                      >
                        Allocate
                      </button>
                    </div>
                  </div>
                ))}

                {priorityQueue.length === 0 && (
                  <p className="text-sm text-slate-400 text-center py-5">
                    No pending shelter requests.
                  </p>
                )}
              </div>
            </section>

            {/* Collection Points */}
            <section
              id="collection-points"
              className="bg-white p-6 rounded-2xl shadow-sm mb-8"
            >
              <h3 className="text-xl font-bold mb-5">
                Collection Points
              </h3>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                {points.map((point) => (
                  <div
                    key={point.id}
                    className="border border-slate-200 rounded-xl p-5"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h4 className="font-bold">
                          {point.name}
                        </h4>

                        <p className="text-sm text-slate-500 mt-1">
                          <MapPin
                            size={14}
                            className="inline mr-1"
                          />
                          {point.address}
                        </p>
                      </div>

                      <span className="text-xs bg-emerald-100 text-emerald-700 px-3 py-1 rounded-full">
                        Active
                      </span>
                    </div>

                    <div className="grid grid-cols-3 gap-2 mt-5">
                      {ITEMS.map((name) => (
                        <div
                          key={name}
                          className="bg-slate-50 rounded-lg p-3"
                        >
                          <p className="text-xs text-slate-500">
                            {name}
                          </p>

                          <p className="font-bold mt-1">
                            {point.inventory?.[name] ?? 0}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}

                {points.length === 0 && (
                  <p className="text-slate-400">
                    No collection points available.
                  </p>
                )}
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
                {/* Add Collection Point */}
                <form
                  onSubmit={createPoint}
                  className="border rounded-xl p-5 space-y-3"
                >
                  <h4 className="font-bold">
                    <Plus size={17} className="inline mr-2" />
                    Add Collection Point
                  </h4>

                  <input
                    className="field"
                    placeholder="Collection point name"
                    value={pointName}
                    onChange={(e) => setPointName(e.target.value)}
                    required
                  />

                  <input
                    className="field"
                    placeholder="Address"
                    value={pointAddress}
                    onChange={(e) => setPointAddress(e.target.value)}
                    required
                  />

                  <div className="grid grid-cols-2 gap-3">
                    <input
                      className="field"
                      type="number"
                      step="any"
                      placeholder="Latitude (optional)"
                      value={pointLat}
                      onChange={(e) => setPointLat(e.target.value)}
                    />

                    <input
                      className="field"
                      type="number"
                      step="any"
                      placeholder="Longitude (optional)"
                      value={pointLng}
                      onChange={(e) => setPointLng(e.target.value)}
                    />
                  </div>

                  <button className="primary-button">
                    Create Collection Point
                  </button>
                </form>

                {/* Add Stock */}
                <form
                  onSubmit={addStock}
                  className="border rounded-xl p-5 space-y-3"
                >
                  <h4 className="font-bold">
                    <Package size={17} className="inline mr-2" />
                    Add Stock
                  </h4>

                  <select
                    className="field"
                    value={stockPoint}
                    onChange={(e) => setStockPoint(e.target.value)}
                    required
                  >
                    <option value="">
                      Select collection point
                    </option>

                    {points.map((point) => (
                      <option key={point.id} value={point.id}>
                        {point.name}
                      </option>
                    ))}
                  </select>

                  <select
                    className="field"
                    value={stockItem}
                    onChange={(e) => setStockItem(e.target.value)}
                  >
                    {ITEMS.map((name) => (
                      <option key={name}>{name}</option>
                    ))}
                  </select>

                  <input
                    className="field"
                    type="number"
                    min="1"
                    value={stockQuantity}
                    onChange={(e) =>
                      setStockQuantity(e.target.value)
                    }
                    required
                  />

                  <button className="primary-button">
                    Add Inventory
                  </button>
                </form>
              </div>
            </section>

            {/* Shelter Requests */}
            <section
              id="shelter-requests"
              className="bg-white p-6 rounded-2xl shadow-sm mb-8"
            >
              <h3 className="text-xl font-bold mb-5">
                Shelter Requests
              </h3>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left min-w-[700px]">
                  <thead className="text-slate-400 border-b">
                    <tr>
                      <th className="py-3">Shelter</th>
                      <th>Item</th>
                      <th>Quantity</th>
                      <th>Urgency</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {requests.map((r) => (
                      <tr key={r.id} className="border-b">
                        <td className="py-4 font-semibold">
                          {r.shelter}
                        </td>

                        <td>{r.item}</td>
                        <td>{r.quantity}</td>

                        <td>
                          <span
                            className={`px-2 py-1 rounded-full text-xs ${
                              r.urgency === "Critical"
                                ? "bg-red-100 text-red-700"
                                : r.urgency === "High"
                                ? "bg-orange-100 text-orange-700"
                                : "bg-slate-100 text-slate-700"
                            }`}
                          >
                            {r.urgency || "Normal"}
                          </span>
                        </td>

                        <td>
                          <StatusBadge status={r.status} />
                        </td>

                        <td className="py-3">
                          <div className="flex flex-wrap gap-2">
                            {r.status === "Pending" && (
                              <>
                                <button
                                  onClick={() =>
                                    allocateRequest(r.id)
                                  }
                                  className="small-green"
                                >
                                  Allocate
                                </button>

                                <button
                                  onClick={() =>
                                    setEditingRequest({
                                      ...r,
                                      urgency: r.urgency || "Normal",
                                    })
                                  }
                                  className="small-blue"
                                >
                                  <Edit size={13} />
                                </button>

                                <button
                                  onClick={() =>
                                    cancelRequest(r.id)
                                  }
                                  className="small-red"
                                >
                                  <Trash2 size={13} />
                                </button>
                              </>
                            )}

                            <button
                              onClick={() => findMatches(r.id)}
                              className="small-blue"
                            >
                              <Search size={13} /> Matches
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}

                    {requests.length === 0 && (
                      <EmptyRow
                        columns={6}
                        text="No shelter requests yet."
                      />
                    )}
                  </tbody>
                </table>
              </div>

              {/* Matching Results */}
              {Object.entries(matches).map(([id, results]) => (
                <div
                  key={id}
                  className="mt-5 p-4 bg-slate-50 rounded-xl"
                >
                  <h4 className="font-bold mb-3">
                    Collection point matches for request #{id}
                  </h4>

                  {Array.isArray(results) &&
                  results.length > 0 ? (
                    results.map((match, index) => (
                      <div
                        key={
                          match.id ||
                          match.collection_point_id ||
                          index
                        }
                        className="flex flex-wrap justify-between gap-2 border-b py-3 last:border-0"
                      >
                        <div>
                          <p className="font-semibold">
                            {match.name ||
                              match.collection_point ||
                              match.point_name ||
                              `Collection Point ${
                                match.collection_point_id || ""
                              }`}
                          </p>

                          <p className="text-xs text-slate-500">
                            {match.address || "Address unavailable"}
                          </p>
                        </div>

                        <span className="text-sm text-emerald-700">
                          {match.available_stock ??
                            match.stock ??
                            match.quantity ??
                            "Stock available"}
                        </span>
                      </div>
                    ))
                  ) : (
                    <p className="text-sm text-slate-500">
                      No matching collection points found.
                    </p>
                  )}
                </div>
              ))}
            </section>

            {/* Edit Request Modal */}
            {editingRequest && (
              <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
                <form
                  onSubmit={updateRequest}
                  className="bg-white rounded-2xl p-6 w-full max-w-md space-y-4 shadow-xl"
                >
                  <div className="flex justify-between">
                    <h3 className="text-xl font-bold">
                      Edit Shelter Request
                    </h3>

                    <button
                      type="button"
                      onClick={() => setEditingRequest(null)}
                    >
                      <X />
                    </button>
                  </div>

                  <input
                    className="field"
                    value={editingRequest.shelter}
                    onChange={(e) =>
                      setEditingRequest({
                        ...editingRequest,
                        shelter: e.target.value,
                      })
                    }
                    required
                  />

                  <select
                    className="field"
                    value={editingRequest.item}
                    onChange={(e) =>
                      setEditingRequest({
                        ...editingRequest,
                        item: e.target.value,
                      })
                    }
                  >
                    {ITEMS.map((name) => (
                      <option key={name}>{name}</option>
                    ))}
                  </select>

                  <input
                    className="field"
                    type="number"
                    min="1"
                    value={editingRequest.quantity}
                    onChange={(e) =>
                      setEditingRequest({
                        ...editingRequest,
                        quantity: e.target.value,
                      })
                    }
                    required
                  />

                  <select
                    className="field"
                    value={editingRequest.urgency}
                    onChange={(e) =>
                      setEditingRequest({
                        ...editingRequest,
                        urgency: e.target.value,
                      })
                    }
                  >
                    <option>Low</option>
                    <option>Normal</option>
                    <option>High</option>
                    <option>Critical</option>
                  </select>

                  <button className="primary-button">
                    Save Changes
                  </button>
                </form>
              </div>
            )}

            {/* Create Shelter Request */}
            <section className="bg-white p-6 rounded-2xl shadow-sm mb-8">
              <h3 className="text-xl font-bold mb-5">
                Create Shelter Request
              </h3>

              <form
                onSubmit={submitRequest}
                className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4"
              >
                <input
                  className="field"
                  placeholder="Shelter name"
                  value={shelter}
                  onChange={(e) => setShelter(e.target.value)}
                  required
                />

                <select
                  className="field"
                  value={item}
                  onChange={(e) => setItem(e.target.value)}
                >
                  {ITEMS.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>

                <input
                  className="field"
                  type="number"
                  min="1"
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                  required
                />

                <select
                  className="field"
                  value={urgency}
                  onChange={(e) => setUrgency(e.target.value)}
                >
                  <option>Low</option>
                  <option>Normal</option>
                  <option>High</option>
                  <option>Critical</option>
                </select>

                <button className="primary-button">
                  <Plus size={17} />
                  Submit Request
                </button>
              </form>
            </section>

            {/* Deliveries */}
            <section
              id="deliveries"
              className="bg-white p-6 rounded-2xl shadow-sm mb-8"
            >
              <h3 className="text-xl font-bold mb-5">
                Delivery Management
              </h3>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left min-w-[700px]">
                  <thead className="text-slate-400 border-b">
                    <tr>
                      <th className="py-3">ID</th>
                      <th>Shelter</th>
                      <th>Item</th>
                      <th>Quantity</th>
                      <th>Volunteer</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {deliveries.map((d) => (
                      <tr key={d.id} className="border-b">
                        <td className="py-4 font-semibold">
                          #{d.id}
                        </td>

                        <td>{d.shelter}</td>
                        <td>{d.item}</td>
                        <td>{d.quantity}</td>
                        <td>{d.volunteer || "Not claimed"}</td>

                        <td>
                          <StatusBadge status={d.status} />
                        </td>

                        <td>
                          {d.status === "Available" && (
                            <button
                              onClick={() => claimDelivery(d.id)}
                              className="small-blue"
                            >
                              Claim
                            </button>
                          )}

                          {d.status === "Claimed" && (
                            <button
                              onClick={() =>
                                completeDelivery(d.id, d.volunteer)
                              }
                              className="small-green"
                            >
                              <CheckCircle size={14} />
                              Complete
                            </button>
                          )}

                          {d.status === "Completed" && (
                            <span className="text-emerald-600 text-xs font-semibold">
                              <CheckCircle
                                size={14}
                                className="inline mr-1"
                              />
                              Finished
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}

                    {deliveries.length === 0 && (
                      <EmptyRow
                        columns={7}
                        text="No deliveries available yet."
                      />
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Volunteers */}
            <section
              id="volunteers"
              className="bg-white p-6 rounded-2xl shadow-sm"
            >
              <h3 className="text-xl font-bold mb-5">
                Volunteer Management
              </h3>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-slate-400 border-b">
                    <tr>
                      <th className="py-3">Volunteer</th>
                      <th>Total Deliveries</th>
                      <th>Completed Deliveries</th>
                    </tr>
                  </thead>

                  <tbody>
                    {volunteers.map((v) => (
                      <tr
                        key={v.id || v.name}
                        className="border-b"
                      >
                        <td className="py-4 font-semibold">
                          {v.name || v.volunteer}
                        </td>

                        <td>{v.total_deliveries ?? 0}</td>
                        <td>{v.completed_deliveries ?? 0}</td>
                      </tr>
                    ))}

                    {volunteers.length === 0 && (
                      <EmptyRow
                        columns={3}
                        text="No volunteers registered yet. Volunteers appear after claiming a delivery."
                      />
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </main>

      {/* Component Styles */}
      <style>{`
        .field {
          width: 100%;
          border: 1px solid #cbd5e1;
          border-radius: 9px;
          padding: 11px 12px;
          background: white;
          outline: none;
          font-size: 14px;
        }

        .field:focus {
          border-color: #10b981;
          box-shadow: 0 0 0 2px #d1fae5;
        }

        .primary-button {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 8px;
          background: #059669;
          color: white;
          padding: 11px 14px;
          border-radius: 9px;
          font-size: 14px;
          font-weight: 600;
          cursor: pointer;
        }

        .primary-button:hover {
          background: #047857;
        }

        .small-green, .small-blue, .small-red {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          color: white;
          padding: 7px 10px;
          border-radius: 7px;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
        }

        .small-green { background: #059669; }
        .small-blue { background: #2563eb; }
        .small-red { background: #dc2626; }
      `}</style>
    </div>
  );
}

// AI Forecast Card

function ForecastCard({ item, result }) {
  if (!result) {
    return (
      <div className="border border-slate-200 rounded-xl p-5">
        <h4 className="font-bold">{item}</h4>
        <p className="text-sm text-slate-500 mt-2">
          No forecast information returned by the backend.
        </p>
      </div>
    );
  }

  if (result.status !== "forecast_available") {
    const minimumDays = result.minimum_history_days ?? 21;
    const minimumRequestDays = 5;

    const historyDays = result.history_days ?? 0;
    const requestDays = result.days_with_requests ?? 0;

    const historyProgress = Math.min(
      (historyDays / minimumDays) * 100,
      100
    );

    const requestProgress = Math.min(
      (requestDays / minimumRequestDays) * 100,
      100
    );

    return (
      <div className="border border-amber-200 bg-amber-50 rounded-xl p-5">
        <div className="flex flex-wrap justify-between items-center gap-3">
          <div>
            <h4 className="font-bold text-slate-800">
              {item}
            </h4>

            <p className="text-xs text-amber-700 mt-1">
              Insufficient historical data
            </p>
          </div>

          <span className="bg-amber-100 text-amber-800 px-3 py-1 rounded-full text-xs font-semibold">
            Awaiting data
          </span>
        </div>

        {/* Forecast readiness progress */}
        <div className="mt-5 space-y-5">

          {/* Calendar history */}
          <div>
            <div className="flex justify-between items-center text-sm mb-2">
              <span className="text-slate-600 font-medium">
                Calendar history
              </span>

              <span className="font-bold text-slate-800">
                {historyDays} / {minimumDays} days
              </span>
            </div>

            <div className="w-full bg-amber-100 rounded-full h-2.5 overflow-hidden">
              <div
                className="bg-amber-500 h-2.5 rounded-full transition-all duration-500"
                style={{
                  width: `${historyProgress}%`,
                }}
              />
            </div>

            <p className="text-xs text-slate-500 mt-1">
              Minimum {minimumDays} calendar days required
            </p>
          </div>

          {/* Days containing requests */}
          <div>
            <div className="flex justify-between items-center text-sm mb-2">
              <span className="text-slate-600 font-medium">
                Days containing requests
              </span>

              <span className="font-bold text-slate-800">
                {requestDays} / {minimumRequestDays} days
              </span>
            </div>

            <div className="w-full bg-amber-100 rounded-full h-2.5 overflow-hidden">
              <div
                className="bg-amber-500 h-2.5 rounded-full transition-all duration-500"
                style={{
                  width: `${requestProgress}%`,
                }}
              />
            </div>

            <p className="text-xs text-slate-500 mt-1">
              Minimum {minimumRequestDays} days with requests required
            </p>
          </div>
        </div>

        {/* Explanation */}
        <div className="mt-5 p-4 bg-white rounded-lg border border-amber-100">
          <p className="text-sm text-amber-800 leading-relaxed">
            {result.message ||
              "More historical request data is required before a forecast can be generated."}
          </p>
        </div>

        <div className="flex items-start gap-2 mt-4">
          <AlertCircle
            size={15}
            className="text-amber-700 shrink-0 mt-0.5"
          />

          <p className="text-xs text-slate-600 leading-relaxed">
            Forecasting becomes available only after both historical
            data requirements are satisfied. Predictions are not
            generated using insufficient training data.
          </p>
        </div>
      </div>
    );
  }

  // Forecast available
  const forecast = result.forecast || [];

  const isColdStart = result.forecast_method === "cold_start_baseline";
  const totalDemand =
    result.total_predicted_demand ?? result.predicted_total_demand ?? 0;

  const maximum = Math.max(
    ...forecast.map(
      (day) => day.predicted_demand ?? day.predicted_quantity ?? 0
    ),
    1
  );

  return (
    <div
      className={`border rounded-xl p-5 ${
        isColdStart
          ? "border-blue-200 bg-blue-50/30"
          : "border-emerald-200 bg-emerald-50/20"
      }`}
    >
      <div className="flex flex-wrap justify-between items-center gap-3 mb-4">
        <div>
          <h4 className="font-bold text-lg text-slate-900">{item}</h4>

          <p className="text-xs text-slate-500 mt-1">
            {isColdStart
              ? "Cold-Start Baseline Estimator (Not trained ML)"
              : result.model || "RandomForestRegressor (Trained ML)"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`px-3 py-1 rounded-full text-xs font-semibold ${
              isColdStart
                ? "bg-blue-100 text-blue-800"
                : "bg-emerald-100 text-emerald-800"
            }`}
          >
            {isColdStart ? "Cold-Start Baseline" : "Random Forest (ML)"}
          </span>

          {result.confidence && (
            <span className="bg-slate-100 text-slate-700 px-3 py-1 rounded-full text-xs font-semibold capitalize">
              Confidence: {result.confidence}
            </span>
          )}
        </div>
      </div>

      {(result.explanation || result.message) && (
        <div className="mb-4 p-3 rounded-lg bg-white border border-slate-200 text-xs text-slate-700 leading-relaxed">
          {result.explanation || result.message}
        </div>
      )}

      {/* Forecast metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
        <div className="bg-slate-50 rounded-lg p-3">
          <p className="text-xs text-slate-500">
            Predicted demand
          </p>

          <p className="text-xl font-bold mt-1">
            {totalDemand}
          </p>

          <p className="text-xs text-slate-400">Units (7 days)</p>
        </div>

        <div className="bg-slate-50 rounded-lg p-3">
          <p className="text-xs text-slate-500">
            History
          </p>

          <p className="text-xl font-bold mt-1">
            {result.history_days}
          </p>

          <p className="text-xs text-slate-400">Days</p>
        </div>

        <div className="bg-slate-50 rounded-lg p-3">
          <p className="text-xs text-slate-500">
            Active days
          </p>

          <p className="text-xl font-bold mt-1">
            {result.days_with_requests}
          </p>

          <p className="text-xs text-slate-400">
            With requests
          </p>
        </div>

        <div className="bg-slate-50 rounded-lg p-3">
          <p className="text-xs text-slate-500">
            MAE
          </p>

          <p className="text-xl font-bold mt-1">
            {result.evaluation?.mean_absolute_error ?? "N/A"}
          </p>

          <p className="text-xs text-slate-400">Units</p>
        </div>
      </div>

      <h5 className="font-semibold text-sm mb-4">
        Seven-day predicted demand
      </h5>

      <div className="space-y-3">
        {forecast.map((day) => {
          const val = day.predicted_demand ?? day.predicted_quantity ?? 0;
          const percentage = (val / maximum) * 100;

          return (
            <div
              key={day.date}
              className="grid grid-cols-[90px_1fr_45px] items-center gap-3"
            >
              <span className="text-xs text-slate-500">
                {new Date(
                  `${day.date}T00:00:00`
                ).toLocaleDateString("en-IN", {
                  day: "2-digit",
                  month: "short",
                })}
              </span>

              <div className="h-3 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${
                    isColdStart ? "bg-blue-500" : "bg-emerald-500"
                  }`}
                  style={{
                    width: `${percentage}%`,
                  }}
                />
              </div>

              <span className="text-sm font-bold text-right">
                {val}
              </span>
            </div>
          );
        })}
      </div>

      <p className="text-xs text-slate-500 mt-5 leading-relaxed">
        Evaluation: {result.evaluation?.method || "Not available"}.
        MAE measures the average absolute difference between
        held-out historical values and predictions; lower is better.
      </p>

      <p className="text-xs text-amber-700 mt-2">
        {result.disclaimer ||
          "Experimental prediction. Actual demand may differ."}
      </p>
    </div>
  );
}


function StatCard({ title, value, icon }) {
  return (
    <div className="bg-white p-5 rounded-2xl shadow-sm">
      <div className="flex justify-between text-slate-500">
        <p className="text-sm">{title}</p>
        <span className="text-emerald-600">{icon}</span>
      </div>

      <h3 className="text-3xl font-bold mt-4">
        {value}
      </h3>
    </div>
  );
}

function StatusBadge({ status }) {
  const styles = {
    Allocated: "bg-emerald-100 text-emerald-700",
    Completed: "bg-emerald-100 text-emerald-700",
    Claimed: "bg-blue-100 text-blue-700",
    Pending: "bg-amber-100 text-amber-700",
    Available: "bg-amber-100 text-amber-700",
    Cancelled: "bg-red-100 text-red-700",
  };

  return (
    <span
      className={`px-3 py-1 rounded-full text-xs ${
        styles[status] || "bg-slate-100 text-slate-700"
      }`}
    >
      {status}
    </span>
  );
}

function EmptyRow({ columns, text }) {
  return (
    <tr>
      <td
        colSpan={columns}
        className="py-6 text-center text-slate-400"
      >
        {text}
      </td>
    </tr>
  );
}

export default App;
