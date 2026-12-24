# CSV -> GXBeamCS, using the API of GXBeamCS commit 2b8ce0f39e827f5e2169588d28500136048fd6af.
using GXBeamCS
using DelimitedFiles
using LinearAlgebra

function read_mesh(directory)
    raw_nodes, node_header = readdlm(joinpath(directory, "nodes.csv"), ',', Float64, '\n'; header=true)
    raw_elements, element_header = readdlm(joinpath(directory, "elements.csv"), ',', Any, '\n'; header=true)
    vec(node_header) == ["id", "u", "v"] || error("Unexpected nodes.csv header")
    vec(element_header) == ["id", "n1", "n2", "n3", "n4", "domain", "E", "G", "nu"] ||
        error("Unexpected elements.csv header")

    nodes = Node{Float64}[]
    elements = MeshElement{Float64}[]
    for i in axes(raw_nodes, 1)
        Int(raw_nodes[i, 1]) == i || error("Node IDs must be sequential and one-based")
        u, v = raw_nodes[i, 2:3]
        all(isfinite, (u, v)) || error("Invalid node coordinates")
        push!(nodes, Node(u, v))
    end
    for i in axes(raw_elements, 1)
        Int(raw_elements[i, 1]) == i || error("Element IDs must be sequential and one-based")
        conn = Int.(raw_elements[i, 2:5])
        length(unique(conn)) == 4 && all(j -> 1 <= j <= length(nodes), conn) ||
            error("Invalid Q4 connectivity at element $i")
        E, G, nu = Float64.(raw_elements[i, 7:9])
        all(isfinite, (E, G, nu)) && E > 0 && G > 0 && -1 < nu < 0.5 ||
            error("Invalid elastic material at element $i")
        isapprox(E, 2G*(1+nu); rtol=1e-8) || error("Inconsistent isotropic material at element $i")

        # rho is mandatory in Material, but not used by compliance_matrix.
        # The physical model has no density or strength data: no mass or failure calculation.
        material = Material(E, E, E, G, G, G, nu, nu, nu, 0.0)
        push!(elements, MeshElement{Float64}(conn, material, 0.0))
    end
    isempty(nodes) && error("Empty mesh")
    isempty(elements) && error("Empty mesh")
    return nodes, elements
end

function check_matrix(A, label)
    all(isfinite, A) || error("$label contains nonfinite entries")
    all(>(0), diag(A)) || error("$label has nonpositive diagonal entries")
    D = Diagonal(1 ./ sqrt.(diag(A)))
    scaled = D * A * D
    asym = maximum(abs, scaled - scaled')
    asym <= 1e-7 || error("$label is not symmetric after diagonal scaling: $asym")
    isposdef(Symmetric((scaled + scaled') / 2)) ||
        error("$label is not positive definite after diagonal scaling")
    return asym
end

function solve_section(directory)
    nodes, elements = read_mesh(directory)
    fem = FEM(nodes, elements)
    # false: retain the common CSF section origin, not the shear center.
    S, sc, tc = compliance_matrix(fem, false)
    check_matrix(S, "Compliance")
    K = inv(S)
    asym = check_matrix(K, "Stiffness")
    all(isfinite, sc) && all(isfinite, tc) || error("Invalid sectional centers")

    # Native GXBeam ordering: axial, shear_u, shear_v, torsion, bending_u, bending_v.
    writedlm(joinpath(directory, "compliance.csv"), S, ',')
    writedlm(joinpath(directory, "stiffness.csv"), K, ',')
    open(joinpath(directory, "properties.csv"), "w") do io
        println(io, "nodes,elements,EA,GA_u,GA_v,GJ,EI_u,EI_v,sc_u,sc_v,tc_u,tc_v,scaled_asymmetry")
        println(io, join((length(nodes), length(elements), K[1,1], K[2,2], K[3,3],
                          K[4,4], K[5,5], K[6,6], sc[1], sc[2], tc[1], tc[2], asym), ','))
    end
    println("Solved ", directory, ": EA=", K[1,1], ", GJ=", K[4,4],
            ", EI_u=", K[5,5], ", EI_v=", K[6,6])
end

isempty(ARGS) && error("Usage: julia --project=/path/GXBeamCS solve.jl output/0 [output/500 ...]")
for directory in ARGS
    solve_section(directory)
end
