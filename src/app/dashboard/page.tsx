import { redirect } from "next/navigation";

// The former placeholder dashboard rendered random numbers. Real tenant data
// lives in the tenant portal.
export default function DashboardRedirect() {
  redirect("/tenant-portal");
}
