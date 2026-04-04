"use client";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useSearchParams, useRouter } from "next/navigation";
import { useState } from "react";
import Input from "@/components/ui/Input";
import Button from "@/components/ui/Button";
import api from "@/lib/api";
import { Leaf, CheckCircle } from "lucide-react";

const schema = z.object({
  password: z.string().min(8, "Min 8 characters"),
  confirm: z.string(),
}).refine(d => d.password === d.confirm, { message: "Passwords don't match", path: ["confirm"] });

type Form = z.infer<typeof schema>;

export default function ResetPasswordPage() {
  const params = useSearchParams();
  const router = useRouter();
  const token = params.get("token") ?? "";
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schema) });

  const onSubmit = async (data: Form) => {
    setError("");
    try {
      await api.post("/auth/reset-password", { token, new_password: data.password });
      setDone(true);
      setTimeout(() => router.push("/login"), 2500);
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? "Reset failed. Link may have expired.");
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-800 via-primary-700 to-primary-600 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-8">
        <div className="flex justify-center mb-6">
          <div className="flex items-center gap-2">
            <div className="bg-primary-600 p-2.5 rounded-xl"><Leaf className="w-6 h-6 text-white" /></div>
            <span className="text-2xl font-black text-primary-700 tracking-tight">PHENOVISTA</span>
          </div>
        </div>
        {done ? (
          <div className="text-center">
            <CheckCircle className="w-12 h-12 text-green-500 mx-auto mb-3" />
            <p className="font-semibold text-gray-800">Password updated!</p>
            <p className="text-sm text-gray-500 mt-1">Redirecting to login...</p>
          </div>
        ) : (
          <>
            <h2 className="text-xl font-bold text-gray-900 mb-1">Set new password</h2>
            <p className="text-sm text-gray-500 mb-6">Choose a strong password for your account.</p>
            {error && <div className="mb-4 p-3 bg-red-50 text-red-700 rounded-lg text-sm">{error}</div>}
            {!token && <div className="mb-4 p-3 bg-amber-50 text-amber-700 rounded-lg text-sm">Invalid or missing reset token.</div>}
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <Input label="New Password" type="password" {...register("password")} error={errors.password?.message} />
              <Input label="Confirm Password" type="password" {...register("confirm")} error={errors.confirm?.message} />
              <Button type="submit" variant="primary" size="lg" loading={isSubmitting} disabled={!token} className="w-full">
                Reset Password
              </Button>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
