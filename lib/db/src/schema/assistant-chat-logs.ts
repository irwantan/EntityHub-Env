import { pgTable, serial, text, timestamp } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod/v4";

export const assistantChatLogsTable = pgTable("assistant_chat_logs", {
  id: serial("id").primaryKey(),
  question: text("question").notNull(),
  answer: text("answer").notNull(),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertAssistantChatLogSchema = createInsertSchema(assistantChatLogsTable).omit({
  id: true,
  createdAt: true,
});
export type InsertAssistantChatLog = z.infer<typeof insertAssistantChatLogSchema>;
export type AssistantChatLog = typeof assistantChatLogsTable.$inferSelect;
