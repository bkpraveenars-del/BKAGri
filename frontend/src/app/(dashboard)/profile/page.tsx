"use client";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { User, Lock, Save } from "lucide-react";
import Card from "@/components/ui/Card";
import Input from "@/components/ui/Input";
import Button from "@/components/ui/Button";
import { useAuthStore } from "@/store/authStore";
import api from "@/lib/api";

export default function ProfilePage() {
  const { user } = useAuthStore();
  const [nameSaved, setNameSaved] = useState(false);
  const [pwSaved, setPwSaved] = useState(false);
  const [pwError, setPwError] = useState("");

  const nameForm = useForm({ defaultValues: { full_name: user?.full_name ?? "" } });
  const pwForm = useForm<{ current: string; new_password: string; confirm: string }>();

  const saveName = async (data: { full_name: string }) => {
    await api.patch("/users/me", data);
    setNameSaved(true);
    setTimeout(() => setNameSaved(false), 2000);
  };

  const savePassword = async (data: { current: string; new_password: string; confirm: string }) => {
    setPwError("");
    if (data.new_password !== data.confirm) { setPwError("Passwords don't match"); return; }
    try {
      await api.patch("/users/me", { password: data.new_password });
      pwForm.reset();
      setPwSaved(true);
      setTimeout(() => setPwSaved(false), 2000);
    } catch (e: any) {
      setPwError(e?.response?.data?.detail ?? "Failed to update password");
    }
  };

  return (
    <div className="p-6 max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-bold text-primary-800">Profile Settings</h1>

      <Card>
        <div className="flex items-center gap-3 mb-5">
          <div className="p-2 bg-primary-100 rounded-xl"><User className="w-5 h-5 text-primary-600" /></div>
          <h2 className="font-semibold text-gray-800">Account Information</h2>
        </div>
        <form onSubmit={nameForm.handleSubmit(saveName)} className="space-y-4">
          <Input label="Full Name" {...nameForm.register("full_name")} />
          <Input label="Email Address" type="email" value={user?.email ?? ""} disabled className="bg-gray-50" />
          <div className="flex items-center gap-3">
            <Button type="submit" variant="secondary" size="sm" loading={nameForm.formState.isSubmitting}>
              <Save className="w-4 h-4" /> Save Name
            </Button>
            {nameSaved && <span className="text-sm text-green-600">✓ Saved</span>}
          </div>
        </form>
      </Card>

      <Card>
        <div className="flex items-center gap-3 mb-5">
          <div className="p-2 bg-amber-100 rounded-xl"><Lock className="w-5 h-5 text-amber-600" /></div>
          <h2 className="font-semibold text-gray-800">Change Password</h2>
        </div>
        {pwError && <div className="mb-4 p-3 bg-red-50 text-red-600 rounded-lg text-sm">{pwError}</div>}
        <form onSubmit={pwForm.handleSubmit(savePassword)} className="space-y-4">
          <Input label="New Password" type="password" {...pwForm.register("new_password")} />
          <Input label="Confirm New Password" type="password" {...pwForm.register("confirm")} />
          <div className="flex items-center gap-3">
            <Button type="submit" variant="secondary" size="sm" loading={pwForm.formState.isSubmitting}>
              <Lock className="w-4 h-4" /> Update Password
            </Button>
            {pwSaved && <span className="text-sm text-green-600">✓ Password updated</span>}
          </div>
        </form>
      </Card>

      <Card className="bg-primary-50 border-primary-200">
        <p className="text-xs text-primary-600">
          Role: <span className="font-semibold capitalize">{user?.role ?? "researcher"}</span>
          {" · "}Joined: <span className="font-semibold">{user?.created_at ? new Date(user.created_at).toLocaleDateString() : "—"}</span>
        </p>
      </Card>
    </div>
  );
}
