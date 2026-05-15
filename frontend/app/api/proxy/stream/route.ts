import { NextRequest, NextResponse } from "next/server";
import { S3Client, GetObjectCommand } from "@aws-sdk/client-s3";
import { getSignedUrl } from "@aws-sdk/s3-request-presigner";

const s3Client = new S3Client({
  region: process.env.AWS_REGION || "us-east-1",
});

async function presignS3(s3Url: string) {
  try {
    const url = new URL(s3Url);
    const bucket = url.hostname;
    const key = url.pathname.slice(1);

    const command = new GetObjectCommand({
      Bucket: bucket,
      Key: key,
    });

    return await getSignedUrl(s3Client, command, { expiresIn: 3600 });
  } catch (error) {
    console.error("Presign error for", s3Url, error);
    return null;
  }
}

export async function POST(req: NextRequest) {
  console.log("Available env vars:", Object.keys(process.env).filter(k => k.includes("API") || k.includes("AWS")));
  const body = await req.json();
  const { query, top_k } = body;

  let backendUrl = process.env.API_SEARCH_URL || "";
  
  // Prefer explicitly set stream URL, otherwise fallback to API_GATEWAY_URL
  if (!backendUrl && process.env.API_STREAM_URL) {
    backendUrl = process.env.API_STREAM_URL;
  } else if (!backendUrl && process.env.API_GATEWAY_URL) {
    const base = process.env.API_GATEWAY_URL.replace(/\/$/, "");
    backendUrl = `${base}/search/stream`;
  }

  if (!backendUrl) {
    return NextResponse.json({ error: "No backend URL configured" }, { status: 500 });
  }
  
  console.log("Proxying to:", backendUrl);

  try {
    const response = await fetch(backendUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k }),
    });

    if (!response.ok) {
      const errorText = await response.text();
      console.error("Backend returned error:", response.status, errorText);
      return NextResponse.json({ error: "Backend error", detail: errorText }, { status: response.status });
    }

    const reader = response.body?.getReader();
    if (!reader) throw new Error("No reader");

    const encoder = new TextEncoder();
    const decoder = new TextDecoder();

    const stream = new ReadableStream({
      async start(controller) {
        let buffer = "";
        
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              try {
                const data = JSON.parse(line.slice(6));
                
                if (data.type === "recipes") {
                  // Presign S3 URLs
                  const recipes = await Promise.all(data.content.map(async (recipe: any) => {
                    if (recipe.image_s3_url?.startsWith("s3://")) {
                      recipe.image_url = await presignS3(recipe.image_s3_url);
                    }
                    return recipe;
                  }));
                  const modifiedLine = `data: ${JSON.stringify({ ...data, content: recipes })}\n\n`;
                  controller.enqueue(encoder.encode(modifiedLine));
                } else {
                  controller.enqueue(encoder.encode(line + "\n\n"));
                }
              } catch (err) {
                controller.enqueue(encoder.encode(line + "\n\n"));
              }
            } else {
              controller.enqueue(encoder.encode(line + "\n\n"));
            }
          }
        }
        controller.close();
      },
    });

    return new NextResponse(stream, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
      },
    });
  } catch (error: any) {
    console.error("Proxy error details:", {
      message: error.message,
      stack: error.stack,
      backendUrl
    });
    return NextResponse.json({ error: "Failed to connect to backend", message: error.message }, { status: 500 });
  }
}


