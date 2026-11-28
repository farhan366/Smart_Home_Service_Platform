import { Navigate, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ServiceDiscovery from "./pages/ServiceDiscovery";
import ProviderPublicProfile from "./pages/ProviderPublicProfile";
import CustomerAddresses from "./pages/CustomerAddresses";
import ProviderDashboard from "./pages/ProviderDashboard";
import BookService from "./pages/BookService";
import CustomerBookings from "./pages/CustomerBookings";
import BookingDetail from "./pages/BookingDetail";
import ProviderJobs from "./pages/ProviderJobs";
import ProviderSchedule from "./pages/ProviderSchedule";
import ProviderRevenue from "./pages/ProviderRevenue";
// Module 3 pages
import SmartRecommendations from "./pages/SmartRecommendations";
import CustomerDisputes from "./pages/CustomerDisputes";
import ProviderDisputes from "./pages/ProviderDisputes";
import ProviderReviews from "./pages/ProviderReviews";
import DisputeDetail from "./pages/DisputeDetail";
import AdminDashboard from "./pages/AdminDashboard";
import AdminDisputes from "./pages/AdminDisputes";
import AdminVerifications from "./pages/AdminVerifications";

export default function App() {
  return (
    <>
      <Navbar />
      <Routes>
        <Route path="/" element={<ServiceDiscovery />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/providers/:id" element={<ProviderPublicProfile />} />
        <Route path="/account/addresses" element={<ProtectedRoute roles={["customer"]}><CustomerAddresses /></ProtectedRoute>} />

        {/* Module 2: customer booking flow */}
        <Route path="/book" element={<ProtectedRoute roles={["customer"]}><BookService /></ProtectedRoute>} />
        <Route path="/book/:providerId" element={<ProtectedRoute roles={["customer"]}><BookService /></ProtectedRoute>} />
        <Route path="/bookings" element={<ProtectedRoute roles={["customer"]}><CustomerBookings /></ProtectedRoute>} />
        <Route path="/bookings/:id" element={<ProtectedRoute roles={["customer"]}><BookingDetail /></ProtectedRoute>} />

        {/* Module 3: customer AI recommendations & disputes */}
        <Route path="/recommendations" element={<ProtectedRoute roles={["customer"]}><SmartRecommendations /></ProtectedRoute>} />
        <Route path="/disputes" element={<ProtectedRoute roles={["customer"]}><CustomerDisputes /></ProtectedRoute>} />
        <Route path="/disputes/:id" element={<ProtectedRoute roles={["customer", "provider", "admin"]}><DisputeDetail /></ProtectedRoute>} />

        {/* Module 2 & 3: technician workspace */}
        <Route path="/provider/jobs" element={<ProtectedRoute roles={["provider"]}><ProviderJobs /></ProtectedRoute>} />
        <Route path="/provider/schedule" element={<ProtectedRoute roles={["provider"]}><ProviderSchedule /></ProtectedRoute>} />
        <Route path="/provider/revenue" element={<ProtectedRoute roles={["provider"]}><ProviderRevenue /></ProtectedRoute>} />
        <Route path="/provider/reviews" element={<ProtectedRoute roles={["provider"]}><ProviderReviews /></ProtectedRoute>} />
        <Route path="/provider/disputes" element={<ProtectedRoute roles={["provider"]}><ProviderDisputes /></ProtectedRoute>} />
        <Route path="/provider/dashboard" element={<ProtectedRoute roles={["provider"]}><ProviderDashboard /></ProtectedRoute>} />

        {/* Module 3: admin analytics, dispute resolution & verification */}
        <Route path="/admin/dashboard" element={<ProtectedRoute roles={["admin"]}><AdminDashboard /></ProtectedRoute>} />
        <Route path="/admin/disputes" element={<ProtectedRoute roles={["admin"]}><AdminDisputes /></ProtectedRoute>} />
        <Route path="/admin/verifications" element={<ProtectedRoute roles={["admin"]}><AdminVerifications /></ProtectedRoute>} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
